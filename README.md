# Reaction wheel roll sizing

A console tool for estimating the ideal motor and reaction-wheel requirements to stop a rocket's roll at a chosen time. The model describes rotation around the rocket's longitudinal axis only.

## Run

Use Python 3.10 or later. Install `matplotlib` for the six simulation plots, then run:

```bash
python main.py
```

The console guides you through the chassis, fins, optional fixed components, wheel, initial conditions, and motor response. Enter `b` to go back. Chassis, fin, and wheel defaults can be edited and saved independently in `default_config.json`; simulation conditions are entered for each run.

## Model

- The chassis consists of a hollow tube and an ogive or parabolic nose. Their materials are selected separately.
- Identical fins are modeled as uniform flat trapezoidal plates. Their mass and roll inertia are included in the rocket properties.
- The wheel is a uniform solid disk. A linear ramp or exponential motor-torque profile is sized to make rocket roll speed zero at the requested time.
- The console reports rocket and wheel mass and inertia, plus ideal motor torque, wheel speed, and mechanical power. Plots show the rocket and wheel response.

The model assumes constant external torque and fixed inertias. It does not check motor electrical limits, actual torque-speed capability, wheel strength, mounting, friction, or control after the requested time. Material densities are nominal; printed PLA is treated as solid.

The French model description and equations are in `documentation_etat_actuel/main.tex`.
