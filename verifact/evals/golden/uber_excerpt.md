You open the Uber app and see a fare: $24. Thirty seconds later, your friend in
the exact same spot types in the same destination and sees $31. Same distance,
same UberX, almost the same time… but a big price gap. Surge pricing is the
obvious answer – more riders than cars. Yet the real story under the hood is
richer and more complex. Uber's app is powered by layers of prediction, routing,
and optimization, not a simple distance×rate formula.

## Behind the Upfront Fare: It's Not Just Distance

When you enter a destination and Uber shows "$27.43", several things happen:

- **Route & ETA prediction:** Uber's system uses mapping data and traffic
  forecasts to pick a route and estimate travel time. Uber engineers built
  DeepETT, a deep-learning traffic model, which forecasts the speed of every
  road segment using billions of GPS pings【71†L55-L64】【71†L65-L73】. The app
  sums those predicted times along your route to get an initial ETA.

- **Base fares and per-minute/distance rates:** Uber starts with a built-in
  formula: a fixed base fee, plus time and distance charges. For example, UberX
  might charge a few cents per minute and per kilometre【19†L10-L15】.

- **Current surge factor:** If demand nearby has spiked (rush hour, rain, a
  football game letting out), a surge multiplier or extra charge gets tacked on.
  Uber's site explicitly says surge kicks in when there are more riders than
  drivers in an area【11†L13-L16】.

- **Hyperlocal tweaks:** Uber's algorithm can adjust fares zone-by-zone.
  Different suburbs or even blocks can have different surge. The Uber website
  confirms the system works in "hyper-local zones" so prices can differ within
  short distances【11†L52-L58】.
