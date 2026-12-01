# Roller Coaster Designer

A desktop roller coaster editor and simulator built with Python's Tkinter GUI toolkit.

## Requirements

- Python 3.10 or newer
- Tkinter, included with most Python installations

The app uses only Python's standard library; no `pip install` step is needed.

To check that Python and Tkinter are available:

```powershell
python --version
python -m tkinter
```

The second command should open a small Tkinter test window. On Linux, if Tkinter
is missing, install your distribution's Tk package (for example,
`sudo apt install python3-tk` on Ubuntu or Debian).

## Run

Open a terminal in the project folder and run:

```powershell
python app.py
```

On systems where the Python 3 command is `python3`, use:

```bash
python3 app.py
```

## Use the app

- Drag the blue points to reshape the track.
- Adjust the starting height and track length with the sliders.
- Select **Ride** to animate the car; live speed, vertical g-force, and height
  appear above the track.
- Check the speed and g-force plots, score, and red safety-failure marker.
- Select **Physics** for an explanation of the calculations.
- Select **Save design** to export the current configuration as a JSON file.
- Select **Reset** to restore the default track.

## Run tests

From the project folder:

```powershell
python -m unittest discover -s tests -v
```
