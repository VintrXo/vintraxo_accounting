from datetime import date

from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    vx_cash_balance = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_current_assets = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_current_liabilities = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_ytd_revenue = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_ytd_expenses = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_ytd_profit = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_total_assets = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_total_liabilities = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_equity = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_operating_cash_flow = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_investing_cash_flow = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_financing_cash_flow = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_trial_debit = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_trial_credit = fields.Monetary(compute='_compute_vx_financial_dashboard', currency_field='currency_id')
    vx_revenue_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_expense_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_profit_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_operating_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_investing_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_financing_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_assets_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_liabilities_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_equity_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_cash_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_current_ratio_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_debt_equity_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_trial_debit_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_trial_credit_bar = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_current_ratio = fields.Float(compute='_compute_vx_financial_dashboard')
    vx_debt_equity = fields.Float(compute='_compute_vx_financial_dashboard')

    @api.depends('currency_id')
    def _compute_vx_financial_dashboard(self):
        MoveLine = self.env['account.move.line']
        Account = self.env['account.account']
        for company in self:
            all_lines = MoveLine.read_group(
                [('company_id', '=', company.id), ('parent_state', '=', 'posted'),
                 ('date', '<=', fields.Date.context_today(self))],
                ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
            )
            accounts = Account.browse([
                row['account_id'][0] for row in all_lines if row.get('account_id')
            ])
            account_types = {account.id: account.account_type for account in accounts}
            totals = {}
            total_debit = total_credit = 0.0
            for row in all_lines:
                if not row.get('account_id'):
                    continue
                kind = account_types[row['account_id'][0]]
                debit, credit = row.get('debit', 0.0), row.get('credit', 0.0)
                total_debit += debit
                total_credit += credit
                totals[kind] = totals.get(kind, 0.0) + (credit - debit if kind in (
                    'liability_payable', 'liability_credit_card', 'liability_current',
                    'liability_non_current', 'equity', 'equity_unaffected',
                ) else debit - credit)
            year_start = date(fields.Date.context_today(self).year, 1, 1)
            ytd_lines = MoveLine.read_group(
                [('company_id', '=', company.id), ('parent_state', '=', 'posted'),
                 ('date', '>=', year_start), ('date', '<=', fields.Date.context_today(self)),
                 ('account_id.account_type', 'in', [
                     'income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost',
                 ])],
                ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
            )
            ytd_accounts = Account.browse([
                row['account_id'][0] for row in ytd_lines if row.get('account_id')
            ])
            ytd_types = {account.id: account.account_type for account in ytd_accounts}
            revenue = expenses = 0.0
            category_totals = {'operating': 0.0, 'investing': 0.0, 'financing': 0.0}
            for row in ytd_lines:
                if not row.get('account_id'):
                    continue
                kind = ytd_types[row['account_id'][0]]
                debit, credit = row.get('debit', 0.0), row.get('credit', 0.0)
                if kind in ('income', 'income_other'):
                    revenue += credit - debit
                else:
                    expenses += debit - credit
            flow_lines = MoveLine.read_group(
                [('company_id', '=', company.id), ('parent_state', '=', 'posted'),
                 ('date', '>=', year_start), ('date', '<=', fields.Date.context_today(self))],
                ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
            )
            flow_accounts = Account.browse([
                row['account_id'][0] for row in flow_lines if row.get('account_id')
            ])
            flow_categories = {account.id: account.vintraxo_cash_flow_category for account in flow_accounts}
            for row in flow_lines:
                if not row.get('account_id'):
                    continue
                category = flow_categories[row['account_id'][0]]
                if category in category_totals:
                    category_totals[category] += row.get('credit', 0.0) - row.get('debit', 0.0)
            assets = sum(totals.get(kind, 0.0) for kind in (
                'asset_receivable', 'asset_cash', 'asset_current', 'asset_prepayments',
            ))
            liabilities = sum(totals.get(kind, 0.0) for kind in (
                'liability_payable', 'liability_credit_card', 'liability_current',
            ))
            equity = totals.get('equity', 0.0) + totals.get('equity_unaffected', 0.0)
            company.vx_cash_balance = totals.get('asset_cash', 0.0)
            company.vx_current_assets = assets
            company.vx_current_liabilities = liabilities
            company.vx_ytd_revenue = revenue
            company.vx_ytd_expenses = expenses
            company.vx_ytd_profit = revenue - expenses
            company.vx_total_assets = sum(totals.get(kind, 0.0) for kind in (
                'asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current',
                'asset_prepayments', 'asset_fixed',
            ))
            company.vx_total_liabilities = liabilities + totals.get('liability_non_current', 0.0)
            company.vx_equity = equity
            company.vx_operating_cash_flow = category_totals['operating']
            company.vx_investing_cash_flow = category_totals['investing']
            company.vx_financing_cash_flow = category_totals['financing']
            company.vx_trial_debit = total_debit
            company.vx_trial_credit = total_credit
            company.vx_current_ratio = assets / liabilities if liabilities else 0.0
            company.vx_debt_equity = liabilities / equity if equity else 0.0
            scale = max(abs(revenue), abs(expenses), abs(revenue - expenses), 1.0)
            company.vx_revenue_bar = min(abs(revenue) / scale * 100.0, 100.0)
            company.vx_expense_bar = min(abs(expenses) / scale * 100.0, 100.0)
            company.vx_profit_bar = min(abs(revenue - expenses) / scale * 100.0, 100.0)
            flow_scale = max(*(abs(value) for value in category_totals.values()), 1.0)
            company.vx_operating_bar = min(abs(category_totals['operating']) / flow_scale * 100.0, 100.0)
            company.vx_investing_bar = min(abs(category_totals['investing']) / flow_scale * 100.0, 100.0)
            company.vx_financing_bar = min(abs(category_totals['financing']) / flow_scale * 100.0, 100.0)
            balance_scale = max(
                abs(company.vx_total_assets),
                abs(company.vx_total_liabilities),
                abs(equity),
                abs(company.vx_cash_balance),
                1.0,
            )
            company.vx_assets_bar = min(abs(company.vx_total_assets) / balance_scale * 100.0, 100.0)
            company.vx_liabilities_bar = min(abs(company.vx_total_liabilities) / balance_scale * 100.0, 100.0)
            company.vx_equity_bar = min(abs(equity) / balance_scale * 100.0, 100.0)
            company.vx_cash_bar = min(abs(company.vx_cash_balance) / balance_scale * 100.0, 100.0)
            ratio_scale = max(abs(company.vx_current_ratio), abs(company.vx_debt_equity), 1.0)
            company.vx_current_ratio_bar = min(abs(company.vx_current_ratio) / ratio_scale * 100.0, 100.0)
            company.vx_debt_equity_bar = min(abs(company.vx_debt_equity) / ratio_scale * 100.0, 100.0)
            trial_balance_scale = max(total_debit, total_credit, 1.0)
            company.vx_trial_debit_bar = min(total_debit / trial_balance_scale * 100.0, 100.0)
            company.vx_trial_credit_bar = min(total_credit / trial_balance_scale * 100.0, 100.0)

    def action_open_vintraxo_report_dashboard(self):
        self.ensure_one()
        dashboard_type = self.env.context.get('dashboard_type')
        actions = {
            'income': 'action_vintraxo_income_dashboard',
            'balance': 'action_vintraxo_balance_dashboard',
            'cash_flow': 'action_vintraxo_cashflow_dashboard',
            'ratios': 'action_vintraxo_ratio_dashboard',
            'trial_balance': 'action_vintraxo_trial_balance_dashboard',
        }
        action = self.env.ref('vintraxo_accounting.' + actions[dashboard_type]).read()[0]
        action['domain'] = [('id', '=', self.id)]
        return action
