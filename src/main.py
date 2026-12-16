from treesit import parse
from pathlib import Path
import typer
import tempfile
from dulwich import porcelain
from scan_python import scan_py
import colorama as co
import asyncio
from hashlib import sha1
import shutil
from shared import SrcFlag
import richui
from rich.text import Text

app = typer.Typer()

from rich.console import Console

console = Console()

from rich.progress import Progress

def get_line(file: Path, line: int) -> str:
    with open(file, 'r') as f:
        return f.readlines()[line - 1]

async def collect_flags_py(node, source):
    return [flag async for flag in scan_py(node, source)]

async def scan_async(target: str):
    if target.startswith("git:"):
        with tempfile.TemporaryDirectory(".git", sha1(target.removeprefix("git:").encode()).hexdigest() + "-", delete=False) as f:
            porcelain.clone(
                source = target.removeprefix("git:").rsplit(":", 1)[0],
                target=str(f),
                checkout = True,
                depth=1
            )

            otarget = target
            target = Path(f).resolve().absolute().resolve()
            if len(otarget.removeprefix("git:").rsplit(":", 1)) == 2:
                target = target / otarget.removeprefix("git:").rsplit(":", 1)[1]

            target = target.resolve().absolute()

            tempdir = Path(f)

    else:
        target = Path(target).resolve()

        tempdir = None

    totalFiles: list[Path] = [p for ext in ("*.py", "*.js", "*.ts", "*.tsx")
                    for p in target.rglob(ext)
                    if p.is_file()]

    allFileFlags: dict[str, list[SrcFlag]] = {}

    def getScoreForFile(flags: list[SrcFlag]) -> float:
        if len(flags) == 0:
            return 0.0

        return (
            sum(map(lambda x: x.ai, flags))
            + sum(map(lambda x: x.mixed, flags)) / 2
        ) / (
            sum(map(lambda x: x.ai, flags))
            + sum(map(lambda x: x.mixed, flags))
            + sum(map(lambda x: x.human, flags))
        ) \
        * (1 - 1 / (len(flags) + 1)) \
        * 100 if len(flags) > 0 else 0

    with Progress(console=console) as p:
        task = p.add_task("Checking files", total=len(totalFiles))

        for file in totalFiles:
            if file.name.endswith(".py"):
                with open(file, 'r') as f:
                    source = f.read()

                node = parse(source, "python")
                flags = scan_py(node, source.encode())
                allFileFlags.setdefault(str(file.absolute()), [])
                async for flag in flags:
                    allFileFlags.setdefault(str(file.absolute()), []).append(flag)

            p.advance(task)

    allFlags = [flag for flags in allFileFlags.values() for flag in flags]
    allAiFlags = list(filter(lambda x: x.ai, allFlags))
    allMixedFlags = list(filter(lambda x: x.mixed, allFlags))
    allHumanFlags = list(filter(lambda x: x.human, allFlags))

    totalAvgScore = (
        (sum(map(getScoreForFile, allFileFlags.values())) / len(allFileFlags.values()))
        if len(allFileFlags.values()) != 0 else
        0
    )

    def show_file_menu(file: str, flags: list[SrcFlag]):
        console.clear()

        score = getScoreForFile(flags)
        localAiFlags = list(filter(lambda x: x.ai, flags))
        localMixedFlags = list(filter(lambda x: x.mixed, flags))
        localHumanFlags = list(filter(lambda x: x.human, flags))

        with console.pager(styles=True):
            console.print((
                f"Average Score: {'[red]' if score > 30 else '[yellow]' if score > 7.5 else '[green]'}"
                f"{score:.2f}%"
                f"[/]"
            ))
            console.print((
                f"AI Flags: "
                f"{'[red]'
                   if len(localAiFlags) > len(flags) / 2 else
                   '[yellow]' if len(localAiFlags) > 0 else '[green]'
                }"
                f"{len(localAiFlags)}"
                f"[/]"
            ))
            console.print((
                f"Mixed Flags: "
                f"{'[red]'
                   if len(localMixedFlags) > 2 * len(flags) / 3 else
                   '[yellow]' if len(localMixedFlags) > 0 else '[green]'
                }"
                f"{len(localMixedFlags)}"
                f"[/]"
            ))
            console.print((
                f"Human Markers: "
                f"{'[green]'
                   if len(localHumanFlags) > len(flags) / 2 else
                   '[yellow]' if len(localHumanFlags) > 0 else '[red]'
                }"
                f"{len(localHumanFlags)}"
                f"[/]"
            ), end='')
            console.print("\n\n", end='')
            console.rule()

            for flag in flags:
                console.print((
                    f"{'[red]-' if flag.ai else '[yellow]-' if flag.mixed else '[green]+'}"
                    f"{flag.score}"
                    f"[/] {Path(file).relative_to(target)}:{flag.line}"
                ))
                console.print(f"    {flag.reason}")
                console.print(f"        [dim]> {Text.from_ansi(get_line(Path(file), flag.line))}[/]")

    def show_main_menu():
        console.print((
            f"Average Score: {'[red]' if totalAvgScore > 30 else '[yellow]' if totalAvgScore > 7.5 else '[green]'}"
            f"{totalAvgScore:.2f}%"
            f"[/]"
        ))
        console.print((
            f"AI Flags: "
            f"{'[red]'
               if len(allAiFlags) > len(allFileFlags.values()) / 2 else
               '[yellow]' if len(allAiFlags) > 0 else '[green]'
            }"
            f"{len(allAiFlags)}"
            f"[/]"
        ))
        console.print((
            f"Mixed Flags: "
            f"{'[red]'
               if len(allMixedFlags) > 2 * len(allFileFlags.values()) / 3 else
               '[yellow]' if len(allMixedFlags) > 0 else '[green]'
            }"
            f"{len(allMixedFlags)}"
            f"[/]"
        ))
        console.print((
            f"Human Markers: "
            f"{'[green]'
               if len(allHumanFlags) > len(allFileFlags.values()) / 2 else
               '[yellow]' if len(allHumanFlags) > 0 else '[red]'
            }"
            f"{len(allHumanFlags)}"
            f"[/]"
        ))
        menu = richui.SelectionMenu([
            (
                "[red]" if getScoreForFile(flags) > 30
                else "[yellow]" if getScoreForFile(flags) > 7.5
                else "[green]"
            ) + str(round(getScoreForFile(flags), 2)) + "[/] " + file for file, flags in allFileFlags.items()
        ], console.size.height - 5)
        choice = menu.prompt(console)
        if choice is None:
            return
        
        chosenFile = list(allFileFlags.keys())[choice]
        show_file_menu(chosenFile, allFileFlags[chosenFile])
        show_main_menu()

    try:
        show_main_menu()
    except KeyboardInterrupt:
        pass

    if tempdir is not None:
        shutil.rmtree(tempdir)

@app.command()
def scan(target: str):
    asyncio.run(scan_async(target))

if __name__ == "__main__":
    app()
