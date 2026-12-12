from enum import StrEnum


class Mission(StrEnum):
    KEPLER = "Kepler"
    K2 = "K2"
    TESS = "TESS"


class Verdict(StrEnum):
    PC = "PC"  # planet candidate
    EB = "EB"  # eclipsing binary
    SPOT = "SPOT"  # starspot
    SYS = "SYS"  # instrument systematic
    OTHER = "OTHER"  # false positive with another cause


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
