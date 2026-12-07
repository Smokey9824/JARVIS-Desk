"""In-app updates from GitHub Releases."""
import hashlib

import httpx
import pytest

from jarvis.system import updater

REPO = "owner/JARVIS-Desk"
DL = f"https://github.com/{REPO}/releases/download/v35.1/JARVIS-Desk-Setup.exe"
PAYLOAD = b"new installer bytes"
SHA = hashlib.sha256(PAYLOAD).hexdigest()


def release(tag="v35.1", digest=f"sha256:{SHA}", url=DL, **extra):
    asset = {"name": "JARVIS-Desk-Setup.exe", "browser_download_url": url, "size": len(PAYLOAD)}
    if digest:
        asset["digest"] = digest
    return {"tag_name": tag, "body": "Fixes", "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
            "draft": False, "prerelease": False, "assets": [asset], **extra}


def client_for(data, status=200, payload=PAYLOAD):
    def handler(req):
        if req.url.host == "api.github.com":
            return httpx.Response(status, json=data)
        return httpx.Response(200, content=payload)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_versions_compare_numerically():
    assert updater.is_newer("v35.1", "35.0") and updater.is_newer("36", "35.9")
    assert updater.is_newer("v35.10", "35.9")
    assert not updater.is_newer("v35.0", "35.0") and not updater.is_newer("35", "35.0")


def test_newer_release_is_offered():
    with client_for(release()) as c:
        info = updater.check(REPO, "35.0", client=c)
    assert info and info.version == "35.1" and info.sha256 == SHA and info.notes == "Fixes"


def test_same_or_older_release_and_no_repo_offer_nothing():
    with client_for(release(tag="v35.0")) as c:
        assert updater.check(REPO, "35.0", client=c) is None
    assert updater.check("", "35.0") is None
    with client_for({}, status=404) as c:
        assert updater.check(REPO, "35.0", client=c) is None


def test_prerelease_and_foreign_download_urls_are_ignored():
    with client_for(release(prerelease=True)) as c:
        assert updater.check(REPO, "35.0", client=c) is None
    with client_for(release(url="https://evil.example/JARVIS-Desk-Setup.exe")) as c:
        assert updater.check(REPO, "35.0", client=c) is None
    with client_for(release(url="https://github.com/other/repo/releases/download/v1/JARVIS-Desk-Setup.exe")) as c:
        assert updater.check(REPO, "35.0", client=c) is None


def test_download_is_verified(tmp_path):
    with client_for(release()) as c:
        info = updater.check(REPO, "35.0", client=c)
        path = updater.download(info, repo=REPO, client=c, dest_dir=tmp_path)
    assert path.read_bytes() == PAYLOAD


def test_tampered_download_is_rejected_and_deleted(tmp_path):
    with client_for(release(), payload=b"something else") as c:
        info = updater.check(REPO, "35.0", client=c)
        with pytest.raises(updater.UpdateError):
            updater.download(info, repo=REPO, client=c, dest_dir=tmp_path)
    assert not list(tmp_path.iterdir())


def test_release_without_checksum_is_not_installed_automatically(tmp_path):
    with client_for(release(digest="")) as c:
        info = updater.check(REPO, "35.0", client=c)
    assert info and info.sha256 == ""
    with pytest.raises(updater.UpdateError):
        updater.download(info, repo=REPO, dest_dir=tmp_path)


def test_dialog_offers_update_and_remind_later(qtbot=None):
    from PySide6.QtWidgets import QApplication
    from jarvis.ui.update_dialog import UpdateDialog
    QApplication.instance() or QApplication([])
    with client_for(release()) as c:
        info = updater.check(REPO, "35.0", client=c)
    d = UpdateDialog(info)
    assert d.update_btn.text() == "Update now" and d.later.text() == "Remind me later"
    d.reject()
    assert d._cancel.is_set()


def test_semantic_versions():
    from jarvis.version import __version__
    assert __version__ == "1.0.0"
    assert updater.is_newer("v1.0.1", "1.0.0") and updater.is_newer("v1.1.0", "1.0.9")
    assert updater.is_newer("v2.0.0", "1.10.3") and not updater.is_newer("v1.0.0", "1.0.0")
