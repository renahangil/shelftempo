# ShelfTempo accessibility

The checks below define the first-release journeys. Run them on the local MVP
and repeat them in staging. Record the commit, scenario, browser version,
assistive technology version where applicable, observed result, and any
limitation for each run.

| Journey | Procedure | Expected result |
| --- | --- | --- |
| Run a comparison by keyboard | Use Tab and Shift+Tab to reach controls. Select the SKU with the arrow keys and Enter. Tab to **Choose date range**, open it with Enter, and use the arrow keys and Enter to select both dates. Adjust inputs, run the comparison, and tab to the results controls. | Focus is visible and follows reading order. All controls and results are reachable without a pointer. |
| Read and edit a scenario with NVDA | Identify the selected SKU, change lead time, enter an invalid value, and navigate to the summary for a valid run. | NVDA reads meaningful labels and units, the input error, and both policies' fill rates. |
| Compare results with and without the chart | In the Results view selector, switch from Chart and table to Table only using the keyboard. Change an input to trigger a rerun. Compare chart and table values for the same run. | The selection survives the rerun. Both views identify each policy and present the same values and units. |
| Distinguish policies without color | Inspect the reference chart in grayscale and measure text and meaningful graphical contrast. | Labels and line styles distinguish the policies. Contrast meets the applicable WCAG AA thresholds for the elements checked. |

## Validation record

The local simulator includes the **Results view** selector below the policy
summary. **Chart and table** is the default. **Table only** keeps the same
summary and daily values visible. The preference persists in the current
session when the app reruns.

### Windows local MVP · 2026-12-06

On Microsoft Edge 158.0.4370.61, keyboard navigation reached the SKU, date
picker, lead time, run button, and results view. Running the comparison again
after changing lead time preserved **Table only**. The two rendered series
matched all 20 policy-day closing inventory values in the table. Direct keyboard
edits of the segmented date fields changed the displayed dates without applying
the range during the check. The calendar path above applied the dates.

In the light theme, the solid blue line and dashed brown line measured 5.49:1
and 5.85:1 against white. The brown line replaced light blue, which measured
1.79:1. Text sampled from the chart legend and axes and from the summary
paragraph measured 13.72:1 against white. Policy labels, line patterns, and
marker shapes distinguish the series without color. The checks used the
[WCAG 2.2 text contrast criterion](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum)
and [non-text contrast criterion](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast).

The browser accessibility tree exposed the SKU and lead-time labels and the
unavailable-date alert. The NVDA 2026.3.2 speech check remains pending. The
observed browser roles and labels do not establish what NVDA announces.

The public feedback route is pending confirmation. Verify its link before the
first release.
