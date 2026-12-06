# Data attribution

Chen, D. (2012). *Online Retail II*. UCI Machine Learning Repository.
[DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D).
The [source dataset](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The local simulator uses the active validated release of historical sales.
Automated tests use synthetic fixtures. The
[data contract](architecture/data-contract.md) describes the classification,
coverage, and daily aggregation rules for the workbook. Record actual
transformations and source lineage with each dataset release. Customer
identifiers and invoice-level records stay outside the serving schema.

The dataset license is separate from the [software license](../LICENSE).
