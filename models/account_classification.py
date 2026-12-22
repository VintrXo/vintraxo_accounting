from odoo import api, fields, models


class AccountAccount(models.Model):
    _inherit = 'account.account'

    vintraxo_ifrs_category = fields.Selection([
        ('operating', 'Operating'),
        ('investing', 'Investing'),
        ('financing', 'Financing'),
        ('income_tax', 'Income Taxes'),
        ('discontinued', 'Discontinued Operations'),
    ], string='IFRS 18 Category', default='operating', help=(
        'Used by the VintraXo IFRS-style statement of profit or loss. '
        'Review this mapping for the entity and its main business activities.'
    ))
    vintraxo_cash_flow_category = fields.Selection([
        ('operating', 'Operating'),
        ('investing', 'Investing'),
        ('financing', 'Financing'),
        ('cash', 'Cash and Cash Equivalents'),
        ('exclude', 'Exclude'),
    ], string='Cash Flow Category', default=lambda self: self._default_cash_flow_category())
    vintraxo_is_inventory = fields.Boolean(string='Inventory for Financial Ratios')

    @api.model
    def _default_cash_flow_category(self):
        account_type = self.env.context.get('default_account_type')
        if account_type == 'asset_cash':
            return 'cash'
        if account_type in ('asset_fixed', 'asset_non_current'):
            return 'investing'
        if account_type in ('equity', 'equity_unaffected', 'liability_non_current'):
            return 'financing'
        if account_type == 'off_balance':
            return 'exclude'
        return 'operating'


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    vintraxo_cash_flow_category = fields.Selection(
        related='account_id.vintraxo_cash_flow_category',
        readonly=True,
        store=True,
    )
    vintraxo_cash_flow_amount = fields.Monetary(
        compute='_compute_vintraxo_cash_flow_amount',
        currency_field='company_currency_id',
        store=True,
        readonly=True,
    )

    @api.depends('debit', 'credit')
    def _compute_vintraxo_cash_flow_amount(self):
        for line in self:
            line.vintraxo_cash_flow_amount = line.credit - line.debit
