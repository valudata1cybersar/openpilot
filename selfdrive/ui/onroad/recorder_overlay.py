import os
import time
import pyray as rl

from openpilot.common.params import Params
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app, FontWeight
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget
from openpilot.system.ui.widgets.button import Button, ButtonStyle

RECORDING_FLAG = "/data/recording_active"


class RecorderOverlay(Widget):
  """Standalone data-recorder on-screen controls.

  Self-scaling to the given rect so the status panel stays in the top strip and the Start/Stop
  button stays in the bottom strip (they never overlap). Renders only when standalone mode is
  active (/data/standalone_mode exists). The button toggles /data/recording_active; hardwared
  maps that to deviceState.started, which starts/stops loggerd+encoderd+sensord and opens/
  finalizes a route like a normal drive.
  """

  def __init__(self):
    super().__init__()
    self._params = Params()
    # button font kept small; the button rect is scaled per-frame
    self._button = Button("Start Recording", self._toggle_recording,
                          font_size=22, button_style=ButtonStyle.PRIMARY, text_padding=10)
    self._rec_start: float | None = None
    self._dumped = False

  def _toggle_recording(self) -> None:
    try:
      if os.path.exists(RECORDING_FLAG):
        os.remove(RECORDING_FLAG)
      else:
        with open(RECORDING_FLAG, "w"):
          pass
    except OSError:
      pass

  def _render(self, rect: rl.Rectangle) -> None:
    if not ui_state.standalone:
      return

    # one-time: record the actual rect we are handed, for tuning
    if not self._dumped:
      try:
        with open("/data/recorder_debug.txt", "w") as f:
          f.write(f"rect x={rect.x:.0f} y={rect.y:.0f} w={rect.width:.0f} h={rect.height:.0f}\n")
      except OSError:
        pass
      self._dumped = True

    recording = ui_state.recording
    if recording and self._rec_start is None:
      self._rec_start = time.monotonic()
    elif not recording:
      self._rec_start = None

    H = rect.height
    fs = int(max(13, min(24, H * 0.085)))      # status font, scaled to height
    pad = max(4, int(fs * 0.35))
    lh = int(fs * 1.35)                          # line height

    # --- status panel: TOP-LEFT, two short lines (kept in the top strip) ---
    dur = (time.monotonic() - self._rec_start) if self._rec_start is not None else 0.0
    h, m, s = int(dur // 3600), int((dur % 3600) // 60), int(dur % 60)
    free = ui_state.sm["deviceState"].freeSpacePercent
    used = max(0.0, 100.0 - free)
    route = self._params.get("CurrentRoute") or ""
    route = route.split("|")[-1][:16] if route else (f"s{int(self._rec_start)}" if self._rec_start is not None else "-")
    lines = [
      f"{'REC' if recording else 'IDLE'}  {h:02d}:{m:02d}:{s:02d}",
      f"{used:.0f}% used  {route}",
    ]

    font = gui_app.font(FontWeight.MEDIUM)
    text_w = max(measure_text_cached(font, line, fs).x for line in lines)
    box_w = int(min(text_w + pad * 2, rect.width - 16))
    box_h = pad * 2 + lh * len(lines)
    panel = rl.Rectangle(rect.x + 8, rect.y + 6, box_w, box_h)
    rl.draw_rectangle_rounded(panel, 0.18, 6, rl.Color(0, 0, 0, 180))
    rec_color = rl.Color(255, 70, 70, 255) if recording else rl.Color(175, 175, 175, 255)
    y = panel.y + pad
    for i, line in enumerate(lines):
      color = rec_color if i == 0 else rl.Color(235, 235, 235, 255)
      rl.draw_text_ex(font, line, rl.Vector2(panel.x + pad, y), fs, 0, color)
      y += lh

    # --- Start/Stop button: BOTTOM-CENTER, scaled (kept in the bottom strip) ---
    bh = int(max(40, min(64, H * 0.24)))
    bw = int(min(rect.width * 0.6, 260))
    bx = rect.x + (rect.width - bw) / 2.0
    by = rect.y + H - bh - int(H * 0.05)
    self._button.set_text("Stop Recording" if recording else "Start Recording")
    self._button.set_button_style(ButtonStyle.DANGER if recording else ButtonStyle.PRIMARY)
    self._button.render(rl.Rectangle(bx, by, bw, bh))
