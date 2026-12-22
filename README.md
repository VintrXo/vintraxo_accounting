# VintraXo Accounting for Odoo 18

VintraXo Accounting adds financial dashboards and accounting reports to Odoo's
`account` module. It is intended as a reporting and workflow extension, not as a
replacement for Odoo Enterprise.

## Features

- Financial overview and focused dashboards for income, balance sheet, cash
  flow, financial ratios, and trial balance.
- Dashboard company scope follows the active companies selected in Odoo's
  multi-company switcher.
- Horizontal comparison charts on each dashboard, plus monthly and account
  category graph views.
- Shortcuts to customer invoices/payments, vendor bills/payments, bank
  statements, journals, taxes, and payment terms.
- Trial balance, profit and loss, balance sheet, general ledger, partner
  ledger, cash flow, financial ratios, and IFRS 18 profit or loss reports.
- Account-level mappings for IFRS 18 presentation, cash flow categories, and
  inventory-based financial ratios.
- Arabic translations for the dashboard and report interface.

## Installation

1. Make this add-on available on the Odoo addons path.
2. Update the Apps list and install **VintraXo Accounting**.
3. After code changes, upgrade the module and restart the Odoo service so the
   server and web client load the updated model fields and views.

The module depends on Odoo's `account` module.

## User documentation

See the [Arabic user guide](docs/user-guide-ar.md) for dashboard navigation,
report parameters, account classifications, and journal-entry input guidance.

## Important limitations

- Report results depend on correct account types and account-level mappings.
- The cash flow report is based on those mappings; review the unclassified or
  excluded movement shown in its reconciliation section.
- IFRS 18 presentation is configurable and should be reviewed by a qualified
  accountant before external or statutory use.
- This add-on does not provide full Odoo Enterprise accounting parity. In
  particular, the Enterprise `account_reports` feature set is not included.
