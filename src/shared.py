import dataclasses

@dataclasses.dataclass
class SrcFlag:
    line: int
    reason: str
    score: float
