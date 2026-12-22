import clauz3
from cz3tools.clidemo.trusted.effects import demo_sort
from cz3tools.filesystem.trusted import contracts as fs


@clauz3.guarantee(fs.only_writes_files_under(clauz3.DirectoryPath("results")))
def main() -> None:
    demo_sort("data/a.bam", "elsewhere/a.bam", "coordinate", 2)
