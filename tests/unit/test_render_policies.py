import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "render_aws_policies.py"


def run(out, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), "--output-dir", str(out), *args],
        capture_output=True,
        encoding="utf-8",
    )


def test_render_ok(tmp_path):
    r = run(
        tmp_path,
        "--account-id",
        "1234-5678-9012",
        "--region",
        "ap-southeast-1",
        "--sub-prefix",
        "repo:me/retail-devops",
    )
    assert r.returncode == 0, r.stderr
    trust = json.loads((tmp_path / "trust-policy.json").read_text())
    subs = trust["Statement"][0]["Condition"]["StringEquals"]["token.actions.githubusercontent.com:sub"]
    assert subs == ["repo:me/retail-devops:environment:staging", "repo:me/retail-devops:environment:prod"]
    perms = (tmp_path / "permissions-policy.json").read_text()
    assert "123456789012" in perms and "<" not in perms
    variables = dict(
        line.split(" = ", 1) for line in (tmp_path / "github-variables.txt").read_text().splitlines()
    )
    for purpose in ("landing", "artifacts", "serving"):
        bucket = variables[f"{purpose.upper()}_BUCKET"]
        assert bucket == f"123456789012-retail-devops-{purpose}"
        assert f'"arn:aws:s3:::{bucket}"' in perms


def test_reject_full_sub(tmp_path):
    r = run(
        tmp_path,
        "--account-id",
        "123456789012",
        "--region",
        "ap-southeast-1",
        "--sub-prefix",
        "repo:me/retail-devops:environment:staging",
    )
    assert r.returncode == 1 and "[ERROR]" in r.stdout


def test_reject_bad_account(tmp_path):
    r = run(tmp_path, "--account-id", "12345", "--region", "ap-southeast-1", "--sub-prefix", "repo:me/x")
    assert r.returncode == 1 and "[ERROR]" in r.stdout
