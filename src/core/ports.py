from serial.tools import list_ports  # pip install pyserial

def enumerate_com_ports() -> list[tuple[str, str]]:
    """
    Returns list of (COMx, display_text)
    """
    out: list[tuple[str, str]] = []
    for p in list_ports.comports():
        desc = p.description or "Serial Port"
        display = f"{p.device} - {desc} ({p.device})"
        out.append((p.device, display))
    return out