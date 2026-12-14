from importlib import resources

import geometric_butterflies


def test_package_is_marked_as_typed():
    assert resources.files(geometric_butterflies).joinpath("py.typed").is_file()


def test_version_is_exposed():
    assert isinstance(geometric_butterflies.__version__, str)
