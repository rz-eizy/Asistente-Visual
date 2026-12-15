from dms_visual_agent import __version__


def test_version_present() -> None:
    assert isinstance(__version__, str)
    assert __version__
