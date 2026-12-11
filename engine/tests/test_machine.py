from benang_merah import machine

X86 = """processor\t: 0
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 7763 64-Core Processor
flags\t\t: fpu sse2 avx2 fma f16c bmi2 avx512f avx512bw avx512_vnni sha_ni
"""
ARM = """processor\t: 0
Features\t: fp asimd evtstrm aes asimddp sve i8mm bf16
CPU implementer\t: 0x41
"""


def on_linux(monkeypatch, tmp_path, cpuinfo):
    path = tmp_path / "cpuinfo"
    path.write_text(cpuinfo, encoding="utf-8")
    monkeypatch.setattr(machine, "_CPUINFO", path)
    monkeypatch.setattr(machine.sys, "platform", "linux")


def test_x86_name_and_the_instructions_that_pick_8_bit_kernels(monkeypatch, tmp_path):
    on_linux(monkeypatch, tmp_path, X86)
    assert machine.cpu_name() == "AMD EPYC 7763 64-Core Processor"
    assert machine.cpu_features() == ["avx2", "fma", "f16c", "avx512f", "avx512bw", "avx512_vnni"]


def test_arm_on_linux_has_no_model_name(monkeypatch, tmp_path):
    on_linux(monkeypatch, tmp_path, ARM)
    assert machine.cpu_name()  # falls back to the processor or the architecture
    assert machine.cpu_features() == ["asimd", "asimddp", "i8mm", "bf16", "sve"]


def test_without_cpuinfo(monkeypatch, tmp_path):
    monkeypatch.setattr(machine, "_CPUINFO", tmp_path / "missing")
    monkeypatch.setattr(machine.sys, "platform", "win32")
    assert machine.cpu_name()
    assert machine.cpu_features() == []


def test_this_machine():
    assert machine.cpu_name()
    assert all(isinstance(feature, str) for feature in machine.cpu_features())
