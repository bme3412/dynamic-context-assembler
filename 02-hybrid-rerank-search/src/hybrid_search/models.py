"""Shared model-loading helper."""

from __future__ import annotations

import torch


def align_weights(module: torch.nn.Module) -> int:
    """Copy every parameter and buffer into freshly allocated, aligned memory.

    safetensors files are memory-mapped, and a tensor's data starts wherever it sits in the
    file. For `cross-encoder/ms-marco-MiniLM-L-6-v2` every tensor lands 2 bytes off a 4-byte
    boundary. On macOS 14.4, Apple's Accelerate BLAS (which torch uses for CPU matmuls) reads
    misaligned float32 data as garbage: the reranker returns NaN, or the process dies with
    SIGBUS inside cblas_sgemv. Cloning gives each tensor its own aligned allocation.

    Returns how many tensors were misaligned, so callers can log it.
    """
    misaligned = 0
    with torch.no_grad():
        for t in [*module.parameters(), *module.buffers()]:
            if t.data_ptr() % t.element_size():
                misaligned += 1
            t.data = t.data.clone()
    return misaligned
