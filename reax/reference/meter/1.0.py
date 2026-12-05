"""Convert pulse counts into litres and summarize a batch."""

from statistics import mean

PULSES_PER_LITRE = 450


def volume(pulses: int) -> float:
    return pulses / PULSES_PER_LITRE


def summarize(samples: list[int]) -> float:
    return mean(volume(sample) for sample in samples)
