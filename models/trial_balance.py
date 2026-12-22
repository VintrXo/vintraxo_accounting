from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import date


class VintraxoTrialBalanceWizard(models.TransientModel):
    _name = 'vintraxo.trial.balance.wizard'
    _description = 'Trial Balance'

    date_from = fields.Date(string='Start Date')
    date_to = fields.Date(string='End Date', required=True, default=fields.Date.context_today)
    report_type = fields.Selection([
        ('trial_balance', 'Trial Balance'),
        ('profit_loss', 'Profit and Loss'),
        ('balance_sheet', 'Balance Sheet'),
        ('general_ledger', 'General Ledger'),
        ('partner_ledger', 'Partner Ledger'),
        ('cash_flow', 'Cash Flow Statement'),
        ('ratios', 'Financial Ratios'),
        ('ifrs_profit_loss', 'IFRS 18 Statement of Profit or Loss'),
    ], required=True, default='trial_balance', string='Report')
    target_move = fields.Selection([
        ('posted', 'Posted Entries'),
        ('all', 'All Entries'),
    ], default='posted', required=True, string='Entries')
    cash_flow_method = fields.Selection([
        ('indirect', 'Indirect Method'),
        ('direct', 'Direct Method'),
    ], default='indirect', required=True, string='Cash Flow Method')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for wizard in self:
            if wizard.date_from and wizard.date_from > wizard.date_to:
                raise UserError(_('The start date must be on or before the end date.'))

    def action_view_report(self):
        self.ensure_one()
        lines = self.env['vintraxo.trial.balance.line']
        domain = [
            ('company_id', '=', self.company_id.id),
            ('date', '<=', self.date_to),
            ('account_id', '!=', False),
        ]
        if self.date_from and self.report_type != 'balance_sheet':
            domain.append(('date', '>=', self.date_from))
        if self.target_move == 'posted':
            domain.append(('parent_state', '=', 'posted'))
        if self.report_type == 'cash_flow':
            date_from = self.date_from or date(self.date_to.year, 1, 1)
            activity_domain = [item for item in domain if item[0] != 'date']
            activity_domain += [('date', '>=', date_from), ('date', '<=', self.date_to)]
            groupby = ['move_id', 'account_id'] if self.cash_flow_method == 'direct' else ['account_id']
            grouped = self.env['account.move.line'].read_group(
                activity_domain, ['debit:sum', 'credit:sum'], groupby, lazy=False,
            )
            accounts = self.env['account.account'].browse(
                row['account_id'][0] for row in grouped if row.get('account_id')
            )
            account_map = {account.id: account for account in accounts}
            activity_totals = {'operating': 0.0, 'investing': 0.0, 'financing': 0.0}
            account_totals = {category: {} for category in activity_totals}
            sequence = 10
            cash_moves = set()
            if self.cash_flow_method == 'direct':
                cash_moves = {
                    row['move_id'][0]
                    for row in grouped
                    if row.get('move_id')
                    and (
                        account_map[row['account_id'][0]].vintraxo_cash_flow_category == 'cash'
                        or account_map[row['account_id'][0]].account_type == 'asset_cash'
                    )
                }
            for row in grouped:
                if not row.get('account_id'):
                    continue
                account = account_map[row['account_id'][0]]
                category = account.vintraxo_cash_flow_category
                if category not in activity_totals or account.account_type == 'asset_cash' or (
                    self.cash_flow_method == 'direct'
                    and (not row.get('move_id') or row['move_id'][0] not in cash_moves)
                ):
                    continue
                amount = row.get('credit', 0.0) - row.get('debit', 0.0)
                activity_totals[category] += amount
                account_totals[category][account.id] = account_totals[category].get(account.id, 0.0) + amount
            category_titles = dict(self.env['account.account']._fields['vintraxo_cash_flow_category'].selection)
            for category in ('operating', 'investing', 'financing'):
                for account_id, amount in sorted(
                    account_totals[category].items(),
                    key=lambda item: (account_map[item[0]].code or '', account_map[item[0]].display_name),
                ):
                    if not amount:
                        continue
                    lines |= lines.create({
                        'wizard_id': self.id,
                        'section': category_titles[category],
                        'account_id': account_id,
                        'label': account_map[account_id].display_name,
                        'balance': amount,
                        'sequence': sequence,
                    })
                    sequence += 1
            cash_domain = [
                ('company_id', '=', self.company_id.id),
                '|',
                ('account_id.account_type', '=', 'asset_cash'),
                ('account_id.vintraxo_cash_flow_category', '=', 'cash'),
            ]
            if self.target_move == 'posted':
                cash_domain.append(('parent_state', '=', 'posted'))
            before = self.env['account.move.line'].read_group(
                cash_domain + [('date', '<', date_from)], ['debit:sum', 'credit:sum'], [], lazy=False,
            )
            through = self.env['account.move.line'].read_group(
                cash_domain + [('date', '<=', self.date_to)], ['debit:sum', 'credit:sum'], [], lazy=False,
            )
            opening_cash = (before[0].get('debit', 0.0) - before[0].get('credit', 0.0)) if before else 0.0
            closing_cash = (through[0].get('debit', 0.0) - through[0].get('credit', 0.0)) if through else 0.0
            rows = [
                (_('Cash Flow Summary'), _('Net cash from operating activities'), activity_totals['operating']),
                (_('Cash Flow Summary'), _('Net cash from investing activities'), activity_totals['investing']),
                (_('Cash Flow Summary'), _('Net cash from financing activities'), activity_totals['financing']),
                (_('Cash Reconciliation'), _('Net change from classified activities'), sum(activity_totals.values())),
                (_('Cash Reconciliation'), _('Unclassified or excluded cash movement'), closing_cash - opening_cash - sum(activity_totals.values())),
                (_('Cash Reconciliation'), _('Cash and cash equivalents at beginning'), opening_cash),
                (_('Cash Reconciliation'), _('Cash and cash equivalents at end'), closing_cash),
                (_('Cash Reconciliation'), _('Change in cash and cash equivalents'), closing_cash - opening_cash),
            ]
            for section, label, amount in rows:
                lines |= lines.create({
                    'wizard_id': self.id, 'section': section, 'metric': label,
                    'label': label, 'date': self.date_to, 'balance': amount, 'sequence': sequence,
                    'line_type': 'subtotal' if section in (_('Cash Flow Summary'), _('Cash Reconciliation')) else 'detail',
                })
                sequence += 1
            return self._line_action(lines)
        if self.report_type == 'ifrs_profit_loss':
            statement_domain = list(domain) + [
                ('account_id.account_type', 'in', [
                    'income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost',
                ]),
            ]
            grouped = self.env['account.move.line'].read_group(
                statement_domain, ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
            )
            accounts = self.env['account.account'].browse([
                row['account_id'][0] for row in grouped if row.get('account_id')
            ])
            account_map = {account.id: account for account in accounts}
            category_titles = dict(self.env['account.account']._fields['vintraxo_ifrs_category'].selection)
            category_totals = {category: 0.0 for category in category_titles}
            category_account_totals = {category: {} for category in category_titles}
            sequence = 10
            for row in grouped:
                if not row.get('account_id'):
                    continue
                account = account_map[row['account_id'][0]]
                category = account.vintraxo_ifrs_category or 'operating'
                amount = row.get('credit', 0.0) - row.get('debit', 0.0)
                category_totals[category] += amount
                category_account_totals[category][account.id] = (
                    category_account_totals[category].get(account.id, 0.0) + amount
                )
            for category in ('operating', 'investing', 'financing', 'income_tax', 'discontinued'):
                account_totals = category_account_totals[category]
                if not account_totals:
                    continue
                ordered_accounts = self.env['account.account'].browse(account_totals.keys()).sorted(
                    lambda account: (account.code or '', account.display_name)
                )
                for account in ordered_accounts:
                    amount = account_totals[account.id]
                    if not amount:
                        continue
                    lines |= lines.create({
                        'wizard_id': self.id,
                        'account_id': account.id,
                        'section': category_titles.get(category),
                        'label': account.display_name,
                        'balance': amount,
                        'sequence': sequence,
                    })
                    sequence += 1
            operating = category_totals['operating']
            investing = category_totals['investing']
            financing = category_totals['financing']
            income_tax = category_totals['income_tax']
            discontinued = category_totals['discontinued']
            subtotals = [
                (_('Operating profit'), operating),
                (_('Profit before financing and income taxes'), operating + investing),
                (_('Profit before income taxes'), operating + investing + financing),
                (_('Profit from continuing operations'), operating + investing + financing + income_tax),
                (_('Profit for the period'), operating + investing + financing + income_tax + discontinued),
            ]
            for label, amount in subtotals:
                lines |= lines.create({
                    'wizard_id': self.id, 'section': _('IFRS 18 Subtotals'),
                    'label': label, 'metric': label, 'balance': amount,
                    'sequence': sequence, 'line_type': 'subtotal',
                })
                sequence += 1
            return self._line_action(lines)
        if self.report_type == 'ratios':
            balance_domain = [
                item for item in domain if not (item[0] == 'date' and item[1] == '>=')
            ]
            grouped_to_date = self._type_totals(balance_domain)
            balances = {}
            for type_value, (debit, credit) in grouped_to_date.items():
                credit_normal = type_value in (
                    'liability_payable', 'liability_credit_card', 'liability_current',
                    'liability_non_current', 'equity', 'equity_unaffected',
                )
                balances[type_value] = credit - debit if credit_normal else debit - credit
            ytd_domain = list(domain)
            ytd_domain = [item for item in ytd_domain if item[0] != 'date']
            ytd_domain += [
                ('date', '>=', date(self.date_to.year, 1, 1)),
                ('date', '<=', self.date_to),
            ]
            ytd = self._type_totals(ytd_domain)
            income = expenses = 0.0
            for type_value, (debit, credit) in ytd.items():
                if type_value in ('income', 'income_other'):
                    income += credit - debit
                elif type_value in ('expense', 'expense_depreciation', 'expense_direct_cost'):
                    expenses += debit - credit
            ytd_grouped = self.env['account.move.line'].read_group(
                ytd_domain, ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
            )
            ytd_accounts = self.env['account.account'].browse(
                row['account_id'][0] for row in ytd_grouped if row.get('account_id')
            )
            ytd_account_map = {account.id: account for account in ytd_accounts}
            operating_profit = sum(
                row.get('credit', 0.0) - row.get('debit', 0.0)
                for row in ytd_grouped
                if row.get('account_id')
                and (ytd_account_map[row['account_id'][0]].vintraxo_ifrs_category or 'operating') == 'operating'
            )
            assets = sum(balances.get(t, 0.0) for t in (
                'asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current',
                'asset_prepayments', 'asset_fixed',
            ))
            current_assets = sum(balances.get(t, 0.0) for t in (
                'asset_receivable', 'asset_cash', 'asset_current', 'asset_prepayments',
            ))
            current_liabilities = sum(balances.get(t, 0.0) for t in (
                'liability_payable', 'liability_credit_card', 'liability_current',
            ))
            liabilities = current_liabilities + balances.get('liability_non_current', 0.0)
            equity = balances.get('equity', 0.0) + balances.get('equity_unaffected', 0.0)
            net_profit = income - expenses
            account_balances = self._account_balances(balance_domain)
            receivables = sum(v for _kind, inventory, v in account_balances.values() if not inventory and _kind == 'asset_receivable')
            cash = balances.get('asset_cash', 0.0)
            inventory = sum(v for _kind, is_inventory, v in account_balances.values() if is_inventory)
            payables = balances.get('liability_payable', 0.0)
            direct_costs = sum(max(debit - credit, 0.0) for kind, (debit, credit) in ytd.items() if kind == 'expense_direct_cost')
            depreciation = sum(max(debit - credit, 0.0) for kind, (debit, credit) in ytd.items() if kind == 'expense_depreciation')
            gross_profit = income - direct_costs
            metrics = [
                (_('Liquidity'), _('Current Ratio'), current_assets / current_liabilities if current_liabilities else 0.0, _('x'), _('Current assets / current liabilities')),
                (_('Liquidity'), _('Quick Ratio'), (current_assets - inventory) / current_liabilities if current_liabilities else 0.0, _('x'), _('(Current assets - inventory) / current liabilities')),
                (_('Liquidity'), _('Cash Ratio'), cash / current_liabilities if current_liabilities else 0.0, _('x'), _('Cash and cash equivalents / current liabilities')),
                (_('Liquidity'), _('Working Capital'), current_assets - current_liabilities, self.company_id.currency_id.symbol, _('Current assets - current liabilities')),
                (_('Profitability'), _('Gross Profit Margin'), gross_profit / income * 100 if income else 0.0, _('%'), _('(Revenue - cost of sales) / revenue × 100')),
                (_('Profitability'), _('Operating Profit Margin'), operating_profit / income * 100 if income else 0.0, _('%'), _('Operating profit / revenue × 100')),
                (_('Profitability'), _('Net Profit Margin'), net_profit / income * 100 if income else 0.0, _('%'), _('Profit for the period / revenue × 100')),
                (_('Profitability'), _('Return on Assets'), net_profit / assets * 100 if assets else 0.0, _('%'), _('Profit for the period / total assets × 100')),
                (_('Profitability'), _('Return on Equity'), net_profit / equity * 100 if equity else 0.0, _('%'), _('Profit for the period / equity × 100')),
                (_('Profitability'), _('EBITDA Margin'), (operating_profit + depreciation) / income * 100 if income else 0.0, _('%'), _('(Operating profit + depreciation) / revenue × 100')),
                (_('Efficiency'), _('Total Asset Turnover'), income / assets if assets else 0.0, _('x'), _('Revenue / total assets')),
                (_('Efficiency'), _('Receivables Turnover'), income / receivables if receivables else 0.0, _('x'), _('Revenue / trade receivables')),
                (_('Efficiency'), _('Days Sales Outstanding'), receivables / income * 365 if income else 0.0, _('days'), _('Trade receivables / revenue × 365')),
                (_('Efficiency'), _('Inventory Turnover'), direct_costs / inventory if inventory else 0.0, _('x'), _('Cost of sales / inventory')),
                (_('Efficiency'), _('Payables Turnover'), direct_costs / payables if payables else 0.0, _('x'), _('Cost of sales / trade payables')),
                (_('Efficiency'), _('Days Payable Outstanding'), payables / direct_costs * 365 if direct_costs else 0.0, _('days'), _('Trade payables / cost of sales × 365')),
                (_('Solvency'), _('Debt to Equity'), liabilities / equity if equity else 0.0, _('x'), _('Total liabilities / equity')),
                (_('Solvency'), _('Debt to Assets'), liabilities / assets * 100 if assets else 0.0, _('%'), _('Total liabilities / total assets × 100')),
                (_('Solvency'), _('Equity Ratio'), equity / assets * 100 if assets else 0.0, _('%'), _('Equity / total assets × 100')),
            ]
            for sequence, (group, label, value, unit, formula) in enumerate(metrics, start=10):
                lines |= lines.create({
                    'wizard_id': self.id, 'section': group, 'metric': label,
                    'metric_value': value, 'unit': unit, 'formula': formula,
                    'date': self.date_to, 'sequence': sequence,
                })
            return self._line_action(lines)
        if self.report_type in ('general_ledger', 'partner_ledger'):
            if self.report_type == 'partner_ledger':
                domain.append(('account_id.account_type', 'in', [
                    'asset_receivable', 'liability_payable',
                ]))
            move_lines = self.env['account.move.line'].search(domain, order='date, move_id, id')
            lines = self.env['vintraxo.trial.balance.line']
            for move_line in move_lines:
                lines |= lines.create({
                    'wizard_id': self.id,
                    'account_id': move_line.account_id.id,
                    'date': move_line.date,
                    'journal_id': move_line.journal_id.id,
                    'partner_id': move_line.partner_id.id,
                    'move_id': move_line.move_id.id,
                    'label': move_line.name,
                    'debit': move_line.debit,
                    'credit': move_line.credit,
                    'balance': move_line.debit - move_line.credit,
                })
            return self._line_action(lines)
        if self.report_type == 'profit_loss':
            domain.append(('account_id.account_type', 'in', [
                'income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost',
            ]))
        elif self.report_type == 'balance_sheet':
            domain.append(('account_id.account_type', 'in', [
                'asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current',
                'asset_prepayments', 'asset_fixed', 'liability_payable', 'liability_credit_card',
                'liability_current', 'liability_non_current', 'equity', 'equity_unaffected',
            ]))

        grouped = self.env['account.move.line'].read_group(
            domain,
            ['debit:sum', 'credit:sum'],
            ['account_id'],
            lazy=False,
        )
        lines = self.env['vintraxo.trial.balance.line']
        account_types = {
            account.id: account.account_type
            for account in self.env['account.account'].browse([
                row['account_id'][0] for row in grouped if row.get('account_id')
            ])
        }
        for row in grouped:
            debit = row.get('debit', 0.0)
            credit = row.get('credit', 0.0)
            account_type = account_types.get(row['account_id'][0])
            balance = debit - credit
            if self.report_type == 'profit_loss' and account_type in ('income', 'income_other'):
                balance = credit - debit
            elif self.report_type == 'balance_sheet' and account_type in (
                'liability_payable', 'liability_credit_card', 'liability_current',
                'liability_non_current', 'equity', 'equity_unaffected',
            ):
                balance = credit - debit
            lines |= lines.create({
                'wizard_id': self.id,
                'account_id': row['account_id'][0],
                'debit': debit,
                'credit': credit,
                'balance': balance,
            })
        return self._line_action(lines)

    def _line_action(self, lines):
        view_ids = {
            'cash_flow': 'view_vintraxo_cash_flow_line_list',
            'ratios': 'view_vintraxo_ratio_line_list',
            'ifrs_profit_loss': 'view_vintraxo_ifrs_profit_loss_line_list',
            'general_ledger': 'view_vintraxo_ledger_line_list',
            'partner_ledger': 'view_vintraxo_ledger_line_list',
        }
        view_id = self.env.ref(
            'vintraxo_accounting.' + view_ids[self.report_type]
            if self.report_type in view_ids else 'vintraxo_accounting.view_vintraxo_trial_balance_line_list'
        ).id
        return {
            'type': 'ir.actions.act_window',
            'name': dict(self._fields['report_type'].selection).get(self.report_type),
            'res_model': 'vintraxo.trial.balance.line',
            'view_mode': 'list',
            'views': [(view_id, 'list')],
            'domain': [('id', 'in', lines.ids)],
            'context': {'search_default_group_by_account': 0},
            'target': 'current',
        }

    def _type_totals(self, domain):
        grouped = self.env['account.move.line'].read_group(
            domain, ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
        )
        accounts = self.env['account.account'].browse([
            row['account_id'][0] for row in grouped if row.get('account_id')
        ])
        types = {account.id: account.account_type for account in accounts}
        totals = {}
        for row in grouped:
            if not row.get('account_id'):
                continue
            account_type = types[row['account_id'][0]]
            debit, credit = row.get('debit', 0.0), row.get('credit', 0.0)
            previous_debit, previous_credit = totals.get(account_type, (0.0, 0.0))
            totals[account_type] = (previous_debit + debit, previous_credit + credit)
        return totals

    def _account_balances(self, domain):
        grouped = self.env['account.move.line'].read_group(
            domain, ['debit:sum', 'credit:sum'], ['account_id'], lazy=False,
        )
        accounts = self.env['account.account'].browse([
            row['account_id'][0] for row in grouped if row.get('account_id')
        ])
        by_id = {account.id: account for account in accounts}
        result = {}
        for row in grouped:
            if not row.get('account_id'):
                continue
            account = by_id[row['account_id'][0]]
            credit_normal = account.account_type in (
                'liability_payable', 'liability_credit_card', 'liability_current',
                'liability_non_current', 'equity', 'equity_unaffected',
            )
            debit, credit = row.get('debit', 0.0), row.get('credit', 0.0)
            balance = credit - debit if credit_normal else debit - credit
            result[account.id] = (account.account_type, account.vintraxo_is_inventory, balance)
        return result


class VintraxoTrialBalanceLine(models.TransientModel):
    _name = 'vintraxo.trial.balance.line'
    _description = 'Trial Balance Line'
    _order = 'sequence, account_id'

    wizard_id = fields.Many2one('vintraxo.trial.balance.wizard', required=True, ondelete='cascade')
    account_id = fields.Many2one('account.account', string='Account')
    code = fields.Char(related='account_id.code', string='Code', readonly=True)
    account_type = fields.Selection(related='account_id.account_type', string='Account Type', readonly=True)
    date = fields.Date(readonly=True)
    journal_id = fields.Many2one('account.journal', readonly=True)
    partner_id = fields.Many2one('res.partner', readonly=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True)
    label = fields.Char(readonly=True)
    metric = fields.Char(readonly=True)
    section = fields.Char(readonly=True)
    line_type = fields.Selection([
        ('detail', 'Detail'),
        ('subtotal', 'Subtotal'),
    ], default='detail', readonly=True)
    formula = fields.Char(readonly=True)
    metric_value = fields.Float(readonly=True)
    unit = fields.Char(readonly=True)
    sequence = fields.Integer(default=10, readonly=True)
    debit = fields.Monetary(currency_field='currency_id', readonly=True)
    credit = fields.Monetary(currency_field='currency_id', readonly=True)
    balance = fields.Monetary(currency_field='currency_id', readonly=True)
    currency_id = fields.Many2one(related='wizard_id.company_id.currency_id', readonly=True)
