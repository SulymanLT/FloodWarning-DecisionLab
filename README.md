# Which high-flow signals justify a response?

**With two daily response slots and a cost ratio of 0.10, the lag rule lowered modeled loss by 41.5% relative to monthly climatology. The monthly policy also performed worse than taking no action.**

![Four USGS gauges | Simulated loss per 1,000 gauge-days, two response slots](comparison.svg)

[Summary table](summary.csv) · [Check the calculations](check.py) · [Research portfolio](https://github.com/SulymanLT/flood-infrastructure-research)

Across 1,827 shared dates, 193 gauge-days exceeded the training-period 95th percentile. Simultaneous exceedances occurred on 36 days. At the 0.10 cost ratio, the lag rule recorded 100 hits from 336 actions versus 82 from 1,054 monthly-rule actions. The marginal value of a second slot depended on the assumed cost. At 0.50 it left lag-rule loss unchanged. The cost ratios are scenario assumptions.

## Check the result

Run `python check.py` with Python 3.10 or later to check the summary checksum and table structure and redraw the figure without network access. After the full workflow below, run the following from the repository root to compare your new results with those aggregates.

```sh
python check.py out/results.json
```

## Methods and reproduction

This retrospective experiment measures simulated losses from decisions based on earlier observations. It does not evaluate issued warnings or actual responses.

Requires Python 3.10+ (standard library only) and public internet. Run:

```sh
python replay.py --out-dir out
```

The 40 anonymous queries fetch [USGS daily mean streamflow](https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily), station-years 2015–2024. Limits, units, missing records, approved status, and source hashes are checked. The results JSON contains aggregate evaluations only; the receipt lists exact public query URLs and canonical sorted-value digests. Provider response ordering/headers can change without changing canonical inputs. Annual coverage below 320 approved nonnegative values fails rather than substituting a gauge. Estimated approved values are not filtered separately. No third-party files are distributed.

[Pilot protocol](PROTOCOL.md) fixes the retrospective holdout, event definition, baseline comparisons and equal-cost assumptions. A high-flow Q95 exceedance is not a flood or a flood impact. Daily labels with a two-day lag are not evidence that values available today were actually published (or approved) before historic warning decisions. The four gauges are a hypothetical allocation portfolio. Hindsight uses outcomes and is a non-operational bound.

## Attribution

Sulyman Lukman Oluwatoyin · Department of Railway Engineering, University of Abuja · [ORCID](https://orcid.org/0009-0009-7205-2823)

Research pilot, December 2026. Cite the repository URL and commit used. Original code is shared for inspection with no additional reuse license granted. Source providers retain their rights. The summary contains aggregate research results only.
