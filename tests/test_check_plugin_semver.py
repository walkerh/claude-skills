import json

import pytest
from check_plugin_semver import main, version_problem


def test_main_reports_bad_files(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"version": "0.3.0-beta.1"}))
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"version": "0.2.1.dev0"}))
    missing = tmp_path / "missing.json"
    missing.write_text("{}")

    assert main([str(good), str(bad), str(missing)]) == 1
    err = capsys.readouterr().err
    assert "good.json" not in err
    assert "bad.json: version '0.2.1.dev0': not SemVer" in err
    assert "missing.json: no version field" in err


def test_main_passes_good_files(tmp_path):
    good = tmp_path / "plugin.json"
    good.write_text(json.dumps({"version": "1.0.0"}))
    assert main([str(good)]) == 0


@pytest.mark.parametrize(
    "version",
    ["0.2.0", "1.10.3", "0.3.0-beta.1", "0.2.1-dev.0", "1.0.0-rc.1+build.5"],
)
def test_valid_versions(version):
    assert version_problem(version) is None


@pytest.mark.parametrize(
    "version",
    ["0.2.1.dev0", "0.3.0b1", "1.0", "v1.0.0", "01.0.0", "1.0.0-beta.01"],
)
def test_not_semver(version):
    assert "not SemVer" in version_problem(version)


@pytest.mark.parametrize("version", ["0.3.0-beta1", "1.0.0-rc.1.dev2"])
def test_fused_number_rejected(version):
    assert "with a dot before its number" in version_problem(version)
