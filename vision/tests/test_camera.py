from pathlib import Path

from vision_service.camera import find_usb_camera


def add_node(sysfs: Path, name: str, device: str, index: int) -> None:
    target = sysfs.parent / "devices" / device
    target.mkdir(parents=True, exist_ok=True)
    node = sysfs / name
    node.mkdir(parents=True)
    (node / "device").symlink_to(target)
    (node / "index").write_text(f"{index}\n")


def test_skips_soc_nodes_and_the_metadata_node(tmp_path: Path) -> None:
    sysfs = tmp_path / "video4linux"
    add_node(sysfs, "video0", "platform/isp", 0)
    add_node(sysfs, "video1", "platform/codec", 0)
    add_node(sysfs, "video3", "platform/usb1/1-1/1-1.2", 1)
    add_node(sysfs, "video2", "platform/usb1/1-1/1-1.2", 0)
    assert find_usb_camera(sysfs) == "/dev/video2"


def test_returns_none_without_a_usb_camera(tmp_path: Path) -> None:
    sysfs = tmp_path / "video4linux"
    add_node(sysfs, "video0", "platform/isp", 0)
    assert find_usb_camera(sysfs) is None
