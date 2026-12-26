# Old Town market houses, St Anne's, mermaid (26 December 2026)

Result: output/renders/Warsaw_{mermaid,anna,market,castle}.png. Views `mermaid` and `anna` are new in city_aerials.py.

- city_market_data.py (py -3.8, seconds) -> data/work/city/market.json: front lines, BDOT footprints split at the ridge, ridge from LiDAR on 23 of 36 houses. The surface model ends at local y 1912; the 13 houses north of it get a ridge 8 m above the eave (assumption). `sheet(side)` gives the rectified photo of one side from two obliques.
- city_market.py: one hand-read recipe per house in `H` (colour, eave, window rows, ground floor, dormers, gable or attic). Generated walls were 2-3 m too high at the eave. Heights about +-0.7 m. Colours on the shaded SE and SW sides are estimates; wall paintings and fine ornament are left out; backs are plain.
- St Anne's: masses, ridges and bell tower from LiDAR, front from the obliques, details simplified. The mermaid figure is only a rough shape.
- Removing generated buildings: "City | detail boxes" are stored by the middle of their base, so add half the height when matching centres. Missing this left old wall piers in front of the new houses.
- Left: three houses beside the square (159342, 159344, 20887) and the streets behind keep generated facades; roofs west of St Anne's are blurry up close; two parked cars at the edge of the square.
