## Layer three: predicting how wrong the prediction is

Here's where it gets genuinely clever.

Even with excellent traffic forecasts, adding up road segments only gives you a *naive* estimate. Reality has quirks no map captures: an unprotected right turn that eats four minutes at 6pm, a pickup zone where finding the passenger reliably takes longer than the driving did, an airport ramp that behaves differently on Sundays.

So Uber runs a second model on top of the first. A routing engine produces a baseline arrival time. Then a neural network called **DeepETA** predicts the *error* in that baseline — the gap between what the map says and what actually happens on trips like this one. The final ETA is the baseline plus that predicted error.

This is called residual learning, and the idea is worth stealing for your own work. Rather than asking a model to solve an entire problem, you let a reliable conventional system handle the bulk of it, then train a model to learn only the part the conventional system consistently gets wrong. It's a smaller, easier question to answer — and the model only has to be good at the leftovers.

The engineering constraint here is brutal. This has to run while you stand there holding your phone, so Uber rebuilt the model around a lighter form of the transformer architecture — the same family of model behind ChatGPT, stripped down for speed. In their published work the median response time is a few milliseconds, with the 95th percentile around 4.

**Why this shows up in your fare:** two trips of identical distance will be priced differently if the model has learned that one route has systematic hidden delays. You aren't being charged for distance. You're being charged for predicted time, and the prediction is informed by what actually happened to thousands of previous trips down that exact road at that exact hour.
