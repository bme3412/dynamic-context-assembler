import torch

from hybrid_search.models import align_weights


def test_align_weights_moves_misaligned_tensors():
    # A float32 tensor whose data starts 2 bytes into a buffer, like a mmap'd safetensors file.
    buf = bytearray(2 + 4 * 8)
    lin = torch.nn.Linear(8, 1, bias=False)
    with torch.no_grad():
        lin.weight.data = torch.frombuffer(buf, dtype=torch.float32, offset=2, count=8).view(1, 8)
    assert lin.weight.data_ptr() % 4 == 2

    assert align_weights(lin) == 1
    assert lin.weight.data_ptr() % 4 == 0
    assert align_weights(lin) == 0
