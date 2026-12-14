import pytest

from agentforge.files import (
    UnsafePathError,
    parse_file_blocks,
    read_tree,
    render_files,
    strip_outer_fence,
    validate_path,
    write_files,
)


def test_parse_file_blocks_extracts_several_files():
    text = (
        "intro ignorada\n"
        '<file path="app/a.py">\nA = 1\n</file>\n'
        '<file path="app/b.py">\nB = 2\n</file>\n'
    )
    assert parse_file_blocks(text) == {"app/a.py": "A = 1\n", "app/b.py": "B = 2\n"}


def test_parse_file_blocks_strips_markdown_fences_inside_block():
    text = '<file path="app/a.py">\n```python\nA = 1\n```\n</file>'
    assert parse_file_blocks(text) == {"app/a.py": "A = 1\n"}


def test_parse_file_blocks_keeps_empty_file_empty_and_last_duplicate_wins():
    text = (
        '<file path="app/__init__.py">\n</file>\n'
        '<file path="app/a.py">\nOLD = 1\n</file>\n'
        '<file path="app/a.py">\nNEW = 2\n</file>'
    )
    files = parse_file_blocks(text)
    assert files["app/__init__.py"] == ""
    assert files["app/a.py"] == "NEW = 2\n"


def test_parse_file_blocks_returns_empty_dict_without_blocks():
    assert parse_file_blocks("solo texto") == {}


def test_strip_outer_fence():
    assert strip_outer_fence("```markdown\n# Título\n```") == "# Título\n"
    assert strip_outer_fence("# Título\n") == "# Título\n"


@pytest.mark.parametrize(
    "path",
    ["/etc/passwd", "../x.py", "app/../../x.py", "app\\x.py", "C:/x.py", "", "app/\x00.py"],
)
def test_validate_path_rejects_dangerous_paths(path):
    with pytest.raises(UnsafePathError):
        validate_path(path, ("app/",))


def test_validate_path_enforces_allowed_prefixes_and_exact_files():
    assert validate_path("app/sub/x.py", ("app/",)) == "app/sub/x.py"
    assert validate_path("./app//x.py", ("app/",)) == "app/x.py"
    assert validate_path("README.md", ("README.md",)) == "README.md"
    with pytest.raises(UnsafePathError):
        validate_path("tests/x.py", ("app/",))
    with pytest.raises(UnsafePathError):
        validate_path("README.md.bak", ("README.md",))
    with pytest.raises(UnsafePathError):
        validate_path("application/x.py", ("app/",))


def test_write_files_creates_nested_files(tmp_path):
    written = write_files(tmp_path, {"app/pkg/mod.py": "X = 1\n"}, ("app/",))
    assert written == ["app/pkg/mod.py"]
    assert (tmp_path / "app/pkg/mod.py").read_text() == "X = 1\n"


def test_write_files_is_atomic_when_one_path_is_invalid(tmp_path):
    files = {"app/ok.py": "X = 1\n", "evil/x.py": "Y = 2\n"}
    with pytest.raises(UnsafePathError):
        write_files(tmp_path, files, ("app/",))
    assert not (tmp_path / "app").exists()


def test_write_files_blocks_symlink_escape(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    project = tmp_path / "project"
    (project / "app").mkdir(parents=True)
    (project / "app" / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(UnsafePathError):
        write_files(project, {"app/link/x.py": "X = 1\n"}, ("app/",))
    assert not (outside / "x.py").exists()


def test_read_tree_and_render_files(tmp_path):
    (tmp_path / "app" / "__pycache__").mkdir(parents=True)
    (tmp_path / "app" / "b.py").write_text("B = 2\n")
    (tmp_path / "app" / "a.py").write_text("A = 1\n")
    (tmp_path / "app" / "notes.txt").write_text("ignorado")
    (tmp_path / "app" / "__pycache__" / "c.py").write_text("ignorado")
    tree = read_tree(tmp_path, ("app", "no_existe"))
    assert list(tree) == ["app/a.py", "app/b.py"]
    rendered = render_files(tree)
    assert rendered.startswith('<file path="app/a.py">\nA = 1\n</file>')
    assert render_files({}) == "(ninguno)"
