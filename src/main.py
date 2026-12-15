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

app = typer.Typer()

from rich.console import Console

console = Console()

from rich.progress import Progress

def get_line(file: Path, line: int) -> str:
    with open(file, 'r') as f:
        return f.readlines()[line]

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
            target = Path(f)
            if len(otarget.removeprefix("git:").rsplit(":", 1)) == 2:
                target = target / otarget.removeprefix("git:").rsplit(":", 1)[1]

            tempdir = Path(f)

    else:
        target = Path(target)

        tempdir = None

    #print("TARGET:", target.resolve())
    #exit()
    totalFiles: list[Path] = [p for ext in ("*.py", "*.js", "*.ts", "*.tsx")
                    for p in target.rglob(ext)
                    if p.is_file()]

    allFileScores = {}

    with Progress(console=console) as p:
        task = p.add_task("Checking files", total=len(totalFiles))

        for file in totalFiles:
            if file.name.endswith(".py"):
                with open(file, 'r') as f:
                    source = f.read()

                node = parse(source, "python")
                flags = scan_py(node, source.encode())
                fileScores = []
                async for flag in flags:
                    console.print((
                        f"{'[green]' if flag.score <= 0 else '[red]'}"
                        + f"{'+' if flag.score > 0 else ''}"
                        + f"{flag.score}"
                        + f"{'[/green]' if flag.score <= 0 else '[/red]'}\t"
                        + f"{file}:{flag.line}\n"
                        + f"    {flag.reason}\n"
                        + f"\t[dim]> {get_line(file, flag.line - 1)}[/dim]"
                    ), end = '\n\n')
                    fileScores.append(flag.score)
                allFileScores[file.name] = (sum(fileScores) / len(fileScores)) if len(fileScores) != 0 else 0

            p.advance(task)

    avgScore = (sum(allFileScores.values()) / len(allFileScores.values())) if len(allFileScores.values()) else 0

    for fileName, fileScore in allFileScores.items():
        console.print((
            f"Avg score for {fileName}: "
            f"{'[red]' if fileScore > 0 else '[green]'}"
            f"{fileScore}"
            f"[/]\n"
        ), end='')

    console.print(f"\n\n")
    console.rule("Average Score")
    console.rule((
        f"{'[red]' if fileScore > 0 else '[green]'}"
        f"{avgScore}"
        f"[/]"
    ))

    if tempdir is not None:
        shutil.rmtree(tempdir)

@app.command()
def scan(target: str):
    asyncio.run(scan_async(target))

if __name__ == "__main__":
    app()
