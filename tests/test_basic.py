"""Basic tests for dbisamhelper."""

from dbisamhelper import __version__


def test_version():
    """Test that the library version is correct."""
    assert __version__ == "0.1.0"
