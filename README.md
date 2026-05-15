# screen-contrast

You're looking at a scanned document, a dim camera feed, or a window rendered
with contrast settings tuned for someone else's monitor. The text is there, but
reading it is work. This tool adds a filter layer with live sliders so you can
pull the image into shape without leaving what you're doing.

Two workflows. **source** captures a monitor, an X11 window, or a webcam — the
enhanced view appears in a floating window with a slider panel at the bottom,
updating as you drag. **file** opens an image or PDF from disk, lets you tune
it on a sample page, then saves the result with those settings baked in.

Webcam capture can also forward the enhanced stream to a v4l2 loopback device,
so other applications — video calls, OBS, anything that reads `/dev/video*` —
see the processed feed instead of the raw one.

| Original | Auto-levels | Sharpen | Negate |
|:---:|:---:|:---:|:---:|
| ![](images/sample.jpg) | ![](images/sample_auto_levels.jpg) | ![](images/sample_sharpen.jpg) | ![](images/sample_negate.jpg) |

Requires Linux, X11, and Python 3.10+.

```bash
./run.sh
```

The script creates a virtualenv, installs dependencies, and writes an `enhance`
launcher to `~/.local/bin`. After that:

```bash
enhance source   # pick a monitor, window, or camera
enhance file     # pick an image or PDF
```

A grid of previews opens. Click the one you want. Drag the sliders — brightness,
contrast, gamma, saturation, sharpness, black and white point, CLAHE. Press `S`
or `Enter` to save, `Q` or `Esc` to quit, `F` to cycle fps (5 / 15 / 30).

For PDFs, you pick one page to tune interactively. Saving applies those settings
to every page — only embedded raster images are replaced, text and vectors stay
as-is.

## Virtual camera

Load the loopback module before starting:

```bash
sudo modprobe v4l2loopback devices=1
pip install pyfakewebcam
```

After picking a camera source the app asks which loopback device to stream to.
You can switch output from the dropdown inside the window while it's running.

---

[MIT](LICENSE)
