import re
from django import forms
from .models import SEOConfig

class SEOConfigForm(forms.ModelForm):
    # Virtual fields for structured editing
    state_title = forms.CharField(required=False, label="State SEO Title")
    state_description = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}), label="State SEO Description")
    state_content = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 10}), label="State Content Body")

    county_title = forms.CharField(required=False, label="County SEO Title")
    county_description = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}), label="County SEO Description")
    county_content = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 10}), label="County Content Body")

    city_title = forms.CharField(required=False, label="City SEO Title")
    city_description = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}), label="City SEO Description")
    city_content = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 10}), label="City Content Body")

    class Meta:
        model = SEOConfig
        exclude = ['project']
        widgets = {
            'db_password': forms.PasswordInput(render_value=True),
            'description_template': forms.Textarea(attrs={'rows': 3}),
            'content_template': forms.Textarea(attrs={'rows': 10}), # Kept as fallback/raw view
            'publish_status': forms.Select(choices=[('publish', 'Publish'), ('draft', 'Draft')]),
            'seo_plugin': forms.Select(choices=[('rankmath', 'Rank Math'), ('yoast', 'Yoast SEO'), ('custom', 'Custom')]),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Add form-control to all fields, except checkbox
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

        # Parse existing content_template to populate virtual fields
        if self.instance and self.instance.content_template:
            parsed = self._parse_template(self.instance.content_template)

            self.fields['state_title'].initial = parsed.get('STATE', {}).get('title', '')
            self.fields['state_description'].initial = parsed.get('STATE', {}).get('description', '')
            self.fields['state_content'].initial = parsed.get('STATE', {}).get('content', '')

            self.fields['county_title'].initial = parsed.get('COUNTY', {}).get('title', '')
            self.fields['county_description'].initial = parsed.get('COUNTY', {}).get('description', '')
            self.fields['county_content'].initial = parsed.get('COUNTY', {}).get('content', '')

            self.fields['city_title'].initial = parsed.get('CITY', {}).get('title', '')
            self.fields['city_description'].initial = parsed.get('CITY', {}).get('description', '')
            self.fields['city_content'].initial = parsed.get('CITY', {}).get('content', '')

    def save(self, commit=True):
        instance = super().save(commit=False)

        # Reconstruct content_template from virtual fields
        instance.content_template = self._build_template()

        if commit:
            instance.save()
        return instance

    def _parse_template(self, content):
        """Simple parser matching utils.py logic"""
        out = {}
        cur_kind = None
        cur_section = None
        buf = []

        def flush():
            nonlocal buf, cur_section, cur_kind
            if cur_kind and cur_section:
                out.setdefault(cur_kind, {})[cur_section] = "\n".join(buf).strip()
            buf = []

        lines = content.split('\n')
        for line in lines:
            line = line.rstrip('\r\n') # keep indentation but remove newline characters
            tag = line.strip()

            # Match Blocks
            m_open = re.fullmatch(r"\[(STATE|COUNTY|CITY)\]", tag)
            m_close = re.fullmatch(r"\[/(STATE|COUNTY|CITY)\]", tag)

            if m_open:
                flush()
                cur_kind = m_open.group(1)
                cur_section = None
                continue
            if m_close:
                flush()
                cur_kind = None
                cur_section = None
                continue

            # Match Sections
            if tag == "[SEO_TITLE]":
                flush(); cur_section = "title"; continue
            if tag == "[/SEO_TITLE]":
                flush(); cur_section = None; continue
            if tag == "[SEO_DESCRIPTION]":
                flush(); cur_section = "description"; continue
            if tag == "[/SEO_DESCRIPTION]":
                flush(); cur_section = None; continue
            if tag == "[CONTENT]":
                flush(); cur_section = "content"; continue
            if tag == "[/CONTENT]":
                flush(); cur_section = None; continue

            if cur_kind and cur_section:
                buf.append(line)

        flush()
        return out

    def _build_template(self):
        cleaned = self.cleaned_data
        parts = []

        for block in ['STATE', 'COUNTY', 'CITY']:
            prefix = block.lower()
            title = cleaned.get(f'{prefix}_title', '')
            desc = cleaned.get(f'{prefix}_description', '')
            content = cleaned.get(f'{prefix}_content', '')

            parts.append(f"[{block}]")
            parts.append("")

            if title:
                parts.append("[SEO_TITLE]")
                parts.append(title)
                parts.append("[/SEO_TITLE]")
                parts.append("")

            if desc:
                parts.append("[SEO_DESCRIPTION]")
                parts.append(desc)
                parts.append("[/SEO_DESCRIPTION]")
                parts.append("")

            if content:
                parts.append("[CONTENT]")
                parts.append(content)
                parts.append("[/CONTENT]")
                parts.append("")

            parts.append(f"[/{block}]")
            parts.append("\n")

        return "\n".join(parts)
