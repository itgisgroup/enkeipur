# -*- coding: utf-8 -*-
{
    'name': 'Enkeipur Kizai - Purchase Approval Workflow',
    'version': '14.0.1.0.0',
    'category': 'Purchase',
    'summary': 'Purchase Order Approval Workflow with Email Notifications and Stock Monitoring',
    'description': """
Purchase Approval Workflow Extension
====================================

This module extends the standard Purchase module with:

* Two-level approval workflow for Purchase Orders
* Email notifications for approval requests and confirmations
* Batch approval functionality
* Dynamic email templates for suppliers
* Stock level monitoring with automatic alerts
* Advanced filtering and search capabilities

Features:
---------
* Purchase Order approval workflow (Draft -> Pending -> Approved/Rejected)
* Email notifications with direct links to PO records
* Batch approval for multiple Purchase Orders
* Customizable email templates
* Stock min/max monitoring with periodic checks
* Advanced filters by approval status, approver, creator
* Security groups and access rights management

Technical:
----------
* Compatible with Odoo 14 Community Edition
* Inherits from purchase.order model
* Custom models for approval workflow and email templates
* Scheduled actions for stock monitoring
* Email templates with dynamic content
    """,
    'author': 'Enkeipur Kizai Development Team',
    'website': 'https://www.enkeipur-kizai.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'purchase',
        'stock',
        'mail',
    ],
    'data': [
        # Security
        'security/purchase_approval_security.xml',
        'security/ir.model.access.csv',
        
        # Data
        'data/email_templates.xml',
        'data/cron_jobs.xml',
        
        # Views
        'views/purchase_order_views.xml',
        'views/purchase_approval_views.xml',
        'views/email_template_dynamic_views.xml',
        'views/stock_monitoring_views.xml',
        'views/menu_items.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'images': ['static/description/icon.png'],
    'installable': True,
    'auto_install': False,
    'application': False,
    'sequence': 100,
    'external_dependencies': {
        'python': [],
    },
}
