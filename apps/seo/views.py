import os
import yaml
from django.views.generic import UpdateView
from django.urls import reverse
from django.shortcuts import get_object_or_404
from django.contrib import messages
from django.conf import settings
from web_project import TemplateLayout
from .models import SEOConfig
from apps.projects.models import Project
from .forms import SEOConfigForm

DEFAULT_CONTENT_TEMPLATE = """[STATE]

[SEO_TITLE]
Donate a Car in {state} | Free Pickup & Receipt
[/SEO_TITLE]

[SEO_DESCRIPTION]
Donate a car in {state}. Fast scheduling, possible free pickup, and donation receipt documentation.
[/SEO_DESCRIPTION]

[CONTENT]
<h1>Car Donation in {state}</h1>

<h2>Browse Donation Locations by County</h2>

{COUNTY_LINKS}
[/CONTENT]

[/STATE]


[COUNTY]

[SEO_TITLE]
Car Donation in {county} County, {state} | Start Today
[/SEO_TITLE]

[SEO_DESCRIPTION]
Donate your vehicle in {county} County, {state}. Simple process, scheduling help, and donation documentation.
[/SEO_DESCRIPTION]

[CONTENT]
<h1>Car Donation in {county} County, {state}</h1>


<h2>Choose a City Near You</h2>

{CITY_LINKS}

<p>
<a href="{STATE_URL}">Return to Car Donation in {state}</a>
</p>
[/CONTENT]

[/COUNTY]


[CITY]

[SEO_TITLE]
Car Donation {city}, {state} | Donate Your Vehicle
[/SEO_TITLE]

[SEO_DESCRIPTION]
Donate a car in {city}, {state}. Start online, schedule pickup, and receive your donation receipt.

[/SEO_DESCRIPTION]

[CONTENT]
<h1>Car Donation in {city}, {state} – Donate Today</h1>

<p>
Transform your unused vehicle into support for local programs with a trusted
<strong>car donation service in {city}, {state}</strong>.
Whether your vehicle runs or not, we make the donation process simple.
</p>

<h2>Start Your Car Donation – Fast & Easy</h2>

<p>
Getting started takes only minutes.
<strong>Call <a href="tel:+18882281050">1-888-228-1050</a></strong>
or complete our secure online form to begin your vehicle donation.
</p>

<h2>Car Donation Services in {city}, {state}</h2>

<p>
We proudly provide vehicle donation pickup throughout
<strong>{city} and surrounding communities</strong>.
We manage the entire process – from towing to donation receipts.
</p>

<h3>How the Donation Process Works</h3>

<ul>
  <li><strong>Step 1:</strong> Share your vehicle details online or by phone.</li>
  <li><strong>Step 2:</strong> Schedule a pickup — towing is free.</li>
  <li><strong>Step 3:</strong> Receive your tax-deductible receipt after sale.</li>
</ul>

<h3>What Makes Our Car Donation Program Different?</h3>

<p>
We focus on making donation easy, meaningful, and beneficial.
</p>

<h4>✔ Donate As-Is</h4>
<p>
No repairs or prep needed — donate working or non-running vehicles.
</p>

<h4>✔ No Selling or Advertising</h4>
<p>
Skip the hassle of listing or negotiating — we handle everything.
</p>

<h4>✔ Helps Local Communities</h4>
<p>
Your donation supports programs that benefit {county} County residents.
</p>

<h3>Vehicles Accepted</h3>

<ul>
  <li>Cars, Trucks, SUVs, Vans</li>
  <li>Motorcycles and ATVs</li>
  <li>RVs, Campers, and Motorhomes</li>
  <li>Boats and Trailers</li>
  <li>Damaged, junk, or unused vehicles</li>
</ul>

<h3>About {city}, {state} – {county} County</h3>

<p>
<strong>{city}</strong> is a community full of energy and growth.
Donating your vehicle locally ensures your contribution
creates impact close to home.
</p>

<h3>Why Donating Makes a Difference</h3>

<ul>
  <li>Provides support to families and veterans</li>
  <li>Reduces waste by recycling unused vehicles</li>
  <li>Funds important community programs</li>
  <li>Offers a positive financial benefit through tax deductions</li>
</ul>

<h4>Donor Story</h4>

<blockquote>
“Donating my old car in {city} was so easy — pickup was fast and helping
the community made it worth it.” – Satisfied Donor
</blockquote>

<h2>Donate a Car in {city} Today</h2>

<p>
Turn your unused vehicle into meaningful change.
<strong>
<a href="https://form.jotform.com/251592604476058">
Donate your car online now
</a>
</strong>
or call <strong>1-888-228-1050</strong> to get started.
</p>
[/CONTENT]

[/CITY]
"""

class SEOManageView(UpdateView):
    model = SEOConfig
    form_class = SEOConfigForm
    template_name = "seo_manage.html"

    def get_object(self, queryset=None):
        project_id = self.kwargs.get('project_id')
        project = get_object_or_404(Project, pk=project_id)
        # Ensure SEOConfig exists
        obj, created = SEOConfig.objects.get_or_create(project=project)
        if created and not obj.content_template:
             obj.content_template = DEFAULT_CONTENT_TEMPLATE
             obj.save()
        return obj

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        context['project'] = self.object.project
        return context

    def get_success_url(self):
        return reverse('seo_manage', kwargs={'project_id': self.object.project.id})

    def form_invalid(self, form):
        messages.error(self.request, f"Error saving configuration: {form.errors}")
        return super().form_invalid(form)

    def form_valid(self, form):
        response = super().form_valid(form)

        if 'generate' in self.request.POST:
            self.generate_files(self.object)
            messages.success(self.request, "Files generated successfully!")
        else:
             messages.success(self.request, "Configuration saved successfully!")

        return response

    def generate_files(self, config):
        website_name = config.project.website_url.replace("https://", "").replace("http://", "").replace("/", "_").replace(":", "")
        # Fallback if no website url
        if not website_name:
            website_name = config.project.name.replace(" ", "_").lower()

        base_dir = os.path.join(settings.BASE_DIR, 'content', website_name)
        os.makedirs(base_dir, exist_ok=True)

        # Use config values or defaults
        template_path = config.template_path or "content.txt"
        publish_status = config.publish_status or "publish"
        seo_plugin = config.seo_plugin or "rankmath"
        sitemap_dir = config.sitemap_dir or "."
        sitemap_chunk_size = config.sitemap_chunk_size or 45000

        # Generate config.yaml
        config_data = {
            'site_url': config.site_url,
            'table_prefix': config.table_prefix,
            'db': {
                'host': config.db_host,
                'user': config.db_user,
                'password': config.db_password,
                'name': config.db_name,
                'port': config.db_port,
                'charset': config.db_charset,
            },
            'root_page_id': config.root_page_id,
            'base_path': config.base_path,
            'state_slug_pattern': config.state_slug_pattern,
            'county_slug_pattern': config.county_slug_pattern,
            'city_slug_pattern': config.city_slug_pattern,
            'template_path': template_path,
            'publish_status': publish_status,
            'seo_plugin': seo_plugin,
            'sitemap_dir': sitemap_dir,
            'sitemap_chunk_size': sitemap_chunk_size,
            'ping_google': config.ping_google,
            'focuskw_meta_key': config.focuskw_meta_key,
        }

        with open(os.path.join(base_dir, 'config.yaml'), 'w') as f:
            yaml.dump(config_data, f, default_flow_style=False)

        # Generate content.txt
        with open(os.path.join(base_dir, 'content.txt'), 'w', encoding='utf-8') as f:
            f.write(config.content_template)
