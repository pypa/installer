import os
import sys
import sysconfig
from pathlib import Path

import pytest

from installer.__main__ import _main as main
from installer.utils import get_scheme_dict


def test_get_scheme_dict():
    d = get_scheme_dict(distribution_name="foo")
    assert set(d.keys()) >= {"purelib", "platlib", "headers", "scripts", "data"}


def test_get_scheme_dict_prefix():
    d = get_scheme_dict(distribution_name="foo", prefix="/foo")
    for key in ("purelib", "platlib", "headers", "scripts", "data"):
        assert d[key].startswith(f"{os.sep}foo"), (
            f"{key} does not start with /foo: {d[key]}"
        )


@pytest.mark.parametrize("key", ["user", "home"])
def test_main_install_scheme(fancy_wheel, tmp_path, key):
    destdir = tmp_path / "stage"
    options = [f"--{key}"]
    variables = {}
    if key == "home":
        home = str(tmp_path / "home")
        options.append(home)
        variables = {"base": home, "platbase": home}

    main([str(fancy_wheel), *options, "--destdir", str(destdir)])
    purelib = Path(
        sysconfig.get_path(
            "purelib", sysconfig.get_preferred_scheme(key), vars=variables
        )
    )
    staged = destdir / purelib.relative_to(purelib.anchor)
    assert (staged / "fancy" / "__init__.py").is_file()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"prefix": "/p", "home": "/h"},
        {"user": True, "prefix": "/p"},
        {"user": True, "home": "/h"},
    ],
)
def test_conflicting_install_schemes(kwargs):
    with pytest.raises(ValueError, match="mutually exclusive"):
        get_scheme_dict("foo", **kwargs)


@pytest.mark.parametrize(("name", "directory"), [("sample", "sample"), ("", "UNKNOWN")])
def test_system_headers(monkeypatch, name, directory):
    monkeypatch.setattr(sys, "base_prefix", sys.prefix)
    scheme = sysconfig.get_preferred_scheme("prefix")
    include = Path(sysconfig.get_path("include", scheme))
    assert Path(get_scheme_dict(name)["headers"]) == include / directory


def test_venv_headers(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setitem(sysconfig.get_config_vars(), "base", str(tmp_path))
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    expected = tmp_path / "include" / "site" / version / "sample"
    assert Path(get_scheme_dict("sample")["headers"]) == expected


def test_venv_user_headers(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "venv"))
    userbase = tmp_path / "user"
    monkeypatch.setitem(sysconfig.get_config_vars(), "userbase", str(userbase))
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    expected = userbase / "include" / "site" / version / "sample"
    assert Path(get_scheme_dict("sample", user=True)["headers"]) == expected


@pytest.mark.parametrize("scheme", ["posix_local", "osx_framework_library"])
def test_explicit_prefix_uses_posix_prefix_scheme(tmp_path, monkeypatch, scheme):
    monkeypatch.setattr(sysconfig, "get_preferred_scheme", lambda key: scheme)
    prefix = str(tmp_path / "custom")
    expected = sysconfig.get_path("purelib", "posix_prefix", vars={"base": prefix})
    assert get_scheme_dict("foo", prefix=prefix)["purelib"] == expected


def test_main(fancy_wheel, tmp_path):
    destdir = tmp_path / "dest"

    main([str(fancy_wheel), "-d", str(destdir)], "python -m installer")

    installed_py_files = destdir.rglob("*.py")

    assert {f.stem for f in installed_py_files} == {"__init__", "__main__", "data"}

    installed_pyc_files = destdir.rglob("*.pyc")
    assert {f.name.split(".")[0] for f in installed_pyc_files} == {
        "__init__",
        "__main__",
    }


def test_main_multiple_wheels(fancy_wheel, another_fancy_wheel, tmp_path):
    destdir = tmp_path / "dest"

    main(
        [str(fancy_wheel), str(another_fancy_wheel), "-d", str(destdir)],
        "python -m installer",
    )

    for wheel_name in ("fancy", "another_fancy"):
        installed_py_files = destdir.rglob(f"**/{wheel_name}/**/*.py")
        assert {f.stem for f in installed_py_files} == {"__init__", "__main__", "data"}

        installed_pyc_files = destdir.rglob(f"**/{wheel_name}/**/*.pyc")
        assert {f.name.split(".")[0] for f in installed_pyc_files} == {
            "__init__",
            "__main__",
        }


def test_main_prefix(fancy_wheel, tmp_path):
    destdir = tmp_path / "dest"

    main([str(fancy_wheel), "-d", str(destdir), "-p", "/foo"], "python -m installer")

    installed_py_files = list(destdir.rglob("*.py"))

    for f in installed_py_files:
        assert str(f.parent).startswith(str(destdir / "foo")), (
            f"path does not respect destdir+prefix: {f}"
        )
    assert {f.stem for f in installed_py_files} == {"__init__", "__main__", "data"}

    installed_pyc_files = destdir.rglob("*.pyc")
    assert {f.name.split(".")[0] for f in installed_pyc_files} == {
        "__init__",
        "__main__",
    }


def test_main_no_pyc(fancy_wheel, tmp_path):
    destdir = tmp_path / "dest"

    main(
        [str(fancy_wheel), "-d", str(destdir), "--no-compile-bytecode"],
        "python -m installer",
    )

    installed_py_files = destdir.rglob("*.py")

    assert {f.stem for f in installed_py_files} == {"__init__", "__main__", "data"}

    installed_pyc_files = destdir.rglob("*.pyc")
    assert set(installed_pyc_files) == set()


@pytest.mark.parametrize(
    "validation_part",
    ["all", "entries", "none"],
)
def test_main_validate_record_all_pass(fancy_wheel, tmp_path, validation_part):
    destdir = tmp_path / "dest"

    main(
        [str(fancy_wheel), "-d", str(destdir), "--validate-record", validation_part],
        "python -m installer",
    )

    installed_py_files = destdir.rglob("*.py")

    assert {f.stem for f in installed_py_files} == {"__init__", "__main__", "data"}

    installed_pyc_files = destdir.rglob("*.pyc")
    assert {f.name.split(".")[0] for f in installed_pyc_files} == {
        "__init__",
        "__main__",
    }
