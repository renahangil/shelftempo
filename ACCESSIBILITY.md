# ShelfTempo accessibility

The checks below define the first-release journeys. Run them on the local MVP
and repeat them in staging. Record the commit, scenario, browser version,
assistive technology version where applicable, observed result, and any
limitation for each run.

| Journey | Procedure | Expected result |
| --- | --- | --- |
| Run a comparison by keyboard | Use Tab and Shift+Tab to reach controls. Use arrow keys and Enter where applicable to select a SKU, adjust parameters, run the reference scenario, and reach the results. | Focus is visible and follows reading order. All controls and results are reachable without a pointer. |
| Read and edit a scenario with NVDA | Identify the selected SKU, change lead time, enter an invalid value, and navigate to the summary for a valid run. | NVDA reads meaningful labels and units, the input error, and both policies' fill rates. |
| Compare results with and without the chart | In the Results view selector, switch from Chart and table to Table only using the keyboard. Change an input to trigger a rerun. Compare chart and table values for the same run. | The selection survives the rerun. Both views identify each policy and present the same values and units. |
| Distinguish policies without color | Inspect the reference chart in grayscale and measure text and meaningful graphical contrast. | Labels and line styles distinguish the policies. Contrast meets the applicable WCAG AA thresholds for the elements checked. |

## Validation record

The local simulator includes the **Results view** selector below the policy
summary. **Chart and table** is the default. **Table only** keeps the same
summary and daily values visible. The preference persists in the current
session when the app reruns.

Browser and NVDA versions, measured contrast, and any observed limitations
will be recorded here after validation. These checks cover the listed journeys
and do not establish full WCAG conformance.

The public feedback route is pending confirmation. Verify its link before the
first release.
