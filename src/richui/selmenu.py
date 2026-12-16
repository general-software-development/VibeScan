from rich.text import Text
from rich.console import Console
import math
from rich.live import Live
from readchar import readkey, key

class SelectionMenu:
    def __init__(self, options: list[str], height: int | None = None):
        self.items = options
        self.height = height
        self.cheight = height
        self.selected = 0  # Offset is calculated from this

    @staticmethod
    def getOffsetFromSelected(height: int, selected: int, length: int) -> int:
        def around(x: float) -> int:
            return math.floor(x + .5)

        if selected <= around(height / 2):
            return 0
        if selected > length - height:
            return length - height

        return selected - around(height / 2)

    @property
    def offset(self) -> int:
        return self.getOffsetFromSelected(self.cheight, self.selected, len(self.items))

    def move(self, delta: int):
        self.selected = max(
            0,
            min(self.selected + delta, len(self.items) - 1)
        )

    def __rich_console__(self, console: Console, options):
        if self.height is None:
            self.cheight = console.size.height

        text = Text()

        visible = self.items[
            self.offset:self.offset + self.cheight
        ]

        for i, item in enumerate(visible):
            index = self.offset + i

            if index == self.selected:
                text.append("> ")
                a = Text.from_markup(item).copy()
                a.stylize("bold")
                text.append_text(a)
            else:
                text.append("  ")
                text.append_text(Text.from_markup(item).copy())
            text.append("\n")

        yield text

    def prompt(self, console: Console) -> int | None:
        with Live(self, auto_refresh=False, transient=True, console=console) as live:
            while True:
                pressed = readkey()

                if pressed == key.UP:
                    self.move(-1)

                elif pressed == key.DOWN:
                    self.move(1)

                elif pressed == key.ENTER:
                    return self.selected

                elif pressed == key.ESC:
                    return None

                live.refresh()
