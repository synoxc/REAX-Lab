"""Convert pulse counts into litres and summarize a batch."""

from statistics import median

PULSES_PER_LITRE = 450


def volume(pulses: int) -> float:
    if pulses < 0:
        raise ValueError("Pulse count must be non-negative")
    return pulses / PULSES_PER_LITRE


def summarize(samples: list[int]) -> float:
    return median(volume(sample) for sample in samples)
