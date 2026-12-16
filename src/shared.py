import dataclasses

@dataclasses.dataclass
class SrcFlag:
    line: int
    reason: str
    score: float
    ai: bool = False
    mixed: bool = False
    human: bool = False
