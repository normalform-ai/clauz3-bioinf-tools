"""The path rule shared by effects that run command-line tools."""


def is_tool_path(path: str) -> bool:
    """Whether a path has one spelling and can be mounted into a container.

    >>> [is_tool_path(p) for p in ("results/a.bam", "/data/a.bam")]
    [True, True]
    >>> [is_tool_path(p) for p in ("", "./a", "a/../b", "a//b", "a/./b", "a:b", "-a")]
    [False, False, False, False, False, False, False]
    """
    return (
        len(path) > 0
        and not path.startswith("-")
        and not path.startswith("./")
        and "/./" not in path
        and ".." not in path
        and "//" not in path
        and "\\" not in path
        and ":" not in path
        and "," not in path
    )
