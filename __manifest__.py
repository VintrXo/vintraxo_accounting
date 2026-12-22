{
    'name': 'VintraXo Accounting',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Trial Balance, Profit & Loss, and Balance Sheet for Community Edition',
    'author': 'VintraXo',
    'depends': ['account'],
    'data': [
        'views/chart_of_account_views.xml',
        'views/trial_balance_views.xml',
        'views/financial_dashboard_views.xml',
        'views/account_classification_views.xml',
        'security/ir.model.access.csv',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
    'assets': {
        'web.assets_backend': [
            'vintraxo_accounting/static/src/css/financial_dashboard.css',
        ],
    },
}
