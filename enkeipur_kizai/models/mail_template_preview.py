# -*- coding: utf-8 -*-

from odoo import models, fields, api


class MailTemplatePreview(models.TransientModel):
    _name = 'mail.template.preview'
    _description = 'Email Template Preview'

    template_name = fields.Char(string='Template Name', readonly=True)
    subject = fields.Char(string='Subject', readonly=True)
    body_html = fields.Html(string='Email Body', readonly=True)
