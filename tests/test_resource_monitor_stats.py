"""ResourceMonitor.get_stats (basestartscript.py) — czysta arytmetyka
peak/średnia nad zbiorami pomiarów RAM/CPU/GPU (klasa wyodrębniana z AST,
bez uruchamiania wątku pomiarowego)."""
import source_extract


def _monitor(ram=(), cpu=(), gpu_mem=(), gpu_util=()):
    cls = source_extract.extract("ResourceMonitor")
    mon = object.__new__(cls)
    mon.ram_measurements = list(ram)
    mon.cpu_measurements = list(cpu)
    mon.gpu_mem_measurements = list(gpu_mem)
    mon.gpu_util_measurements = list(gpu_util)
    return mon


def test_cpu_average_and_peak():
    stats = _monitor(cpu=[10, 20, 30]).get_stats()
    assert stats["cpu_avg_percent"] == 20
    assert stats["cpu_peak_percent"] == 30


def test_ram_peak():
    assert _monitor(ram=[100, 250, 120]).get_stats()["ram_peak_mb"] == 250


def test_gpu_peak_and_average():
    stats = _monitor(gpu_mem=[40, 80], gpu_util=[25, 75]).get_stats()
    assert stats["gpu_mem_peak_mb"] == 80
    assert stats["gpu_util_avg_percent"] == 50


def test_single_measurement_average_equals_peak():
    stats = _monitor(ram=[42.5], cpu=[7.0], gpu_util=[9.0]).get_stats()
    assert stats["ram_peak_mb"] == 42.5
    assert stats["cpu_avg_percent"] == stats["cpu_peak_percent"] == 7.0
    assert stats["gpu_util_avg_percent"] == 9.0


def test_empty_measurements_give_zeros():
    assert _monitor().get_stats() == {
        "ram_peak_mb": 0,
        "cpu_avg_percent": 0,
        "cpu_peak_percent": 0,
        "gpu_mem_peak_mb": 0,
        "gpu_util_avg_percent": 0,
    }


def test_stats_have_exactly_documented_keys():
    assert set(_monitor(cpu=[1]).get_stats()) == {
        "ram_peak_mb",
        "cpu_avg_percent",
        "cpu_peak_percent",
        "gpu_mem_peak_mb",
        "gpu_util_avg_percent",
    }
