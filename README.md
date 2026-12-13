# Reaction wheel roll sizing

A console tool for estimating the ideal motor and reaction-wheel requirements to stop a rocket's roll at a chosen time. The model describes rotation around the rocket's longitudinal axis only.

## Run

Use Python 3.10 or later. Install Plotly for the interactive graphs, then run:

```bash
python -m pip install -r requirements.txt
python main.py
```

The console guides you through the chassis, fins, optional fixed components, wheel, initial conditions, and motor response. Enter `b` to go back. Chassis, fin, and wheel defaults can be edited and saved independently in `default_config.json`; simulation conditions are entered for each run.

One browser tab displays two interactive figures: the six time histories and the ideal motor torque versus relative wheel speed in rpm. Hover over the curves to inspect sampled values and use the toolbar to zoom. The torque-speed curve describes the simulated demand, not a real motor's capacity. Very large simulations can make the browser slow.

## Model

- The chassis consists of a hollow tube and an ogive or parabolic nose. Their materials are selected separately.
- Identical fins are modeled as uniform flat trapezoidal plates. Their mass and roll inertia are included in the rocket properties.
- The wheel is a uniform solid disk or annulus. A linear ramp or exponential motor-torque profile is sized to make rocket roll speed zero at the requested time.
- The console reports rocket and wheel mass and inertia, plus ideal motor torque, wheel speed, and mechanical power. Plots show the rocket and wheel response.

Each run can use zero external torque or a constant external disturbance estimated from the signed initial angular acceleration. A disturbance in the direction of the initial roll increases the motor demand. Inertias remain fixed. The annulus represents only the outer ring; its hub, spokes, and fasteners are not included. The model does not check motor electrical limits, actual torque-speed capability, wheel strength, mounting, friction, or control after the requested time. Material densities are nominal; printed PLA is treated as solid.

The French model description and equations are in `documentation_etat_actuel/main.tex`.
