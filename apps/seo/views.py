import os
import re
import yaml
import json
from django.views.generic import UpdateView, ListView, View
from django.urls import reverse
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib import messages
from django.conf import settings
from web_project import TemplateLayout
from .models import SEOConfig, Location, GeneratedPage
from apps.projects.models import Project
from .forms import SEOConfigForm
from .generator import SEOGenerator
from .generator_db import WPDB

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

class SEOListView(ListView):
    model = Project
    template_name = "seo_project_list.html"
    context_object_name = "projects"

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context

    def get_queryset(self):
        # We can filter only projects that have SEO config or show all, but user said "show projects in the all projects"
        # and "seo page needs to have a different table".
        # Showing all projects is safer to ensure consistency.
        # We also want to prefetch seo_config to avoid N+1 queries in the table
        return Project.objects.all().order_by('-created_at')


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
        # Load States for the Generator Tab
        context['states'] = Location.objects.values('state', 'state_abbr').distinct().order_by('state')
        return context

    def get_success_url(self):
        return reverse('seo_manage', kwargs={'project_id': self.object.project.id})

    def form_invalid(self, form):
        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'status': 'error', 'errors': form.errors}, status=400)

        messages.error(self.request, f"Error saving configuration: {form.errors}")
        return super().form_invalid(form)

    def form_valid(self, form):
        # Handle regular save
        response = super().form_valid(form)

        # Always generate files on save as requested ("background whle clicking save")
        self.generate_files(self.object)

        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
             return JsonResponse({'status': 'success'})

        messages.success(self.request, "Configuration saved & files generated successfully!")
        return response

    def generate_files(self, config):
        pass # Original file gen logic kept or moved? User said "without loosing any funcansanlaty".
        # I'll keep the original logic for "generate_files" button if it exists, or assuming "generate" meant the new logic.
        # But looking at old code, there was a "generate" button. I will restore it below.

        if config.project.website_url:
            # Remove protocol
            website_name = config.project.website_url.replace("https://", "").replace("http://", "")
            # Sanitize for filesystem (remove invalid chars)
            website_name = re.sub(r'[\\/*?:"<>|]', '_', website_name)
            # Normalize whitespace
            website_name = website_name.strip()

        if not website_name:
             website_name = re.sub(r'[\\/*?:"<>|]', '_', config.project.name.replace(" ", "_").lower())

        base_dir = os.path.join(settings.BASE_DIR, 'content', website_name)
        os.makedirs(base_dir, exist_ok=True)

        # Use config values or defaults
        publish_status = config.publish_status or "publish"
        seo_plugin = config.seo_plugin or "rankmath"
        sitemap_dir = config.sitemap_dir or "."
        sitemap_chunk_size = config.sitemap_chunk_size or 45000

        # Generate config.yaml
        template_filename = f"{website_name}_content.txt"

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
            'template_path': template_filename,
            'publish_status': publish_status,
            'seo_plugin': seo_plugin,
            'sitemap_dir': sitemap_dir,
            'sitemap_chunk_size': sitemap_chunk_size,
            'focuskw_meta_key': config.focuskw_meta_key,
            'update_slugs': config.update_slugs,
        }

        with open(os.path.join(base_dir, 'config.yaml'), 'w') as f:
            yaml.dump(config_data, f, default_flow_style=False)

        # Generate content file using the dynamic name
        with open(os.path.join(base_dir, template_filename), 'w', encoding='utf-8') as f:
            f.write(config.content_template)


# AJAX Views
class LocationAjaxView(View):
    def get(self, request, project_id=None):
        action = request.GET.get('action')

        if action == 'load_counties':
            states = request.GET.getlist('states[]')
            counties = Location.objects.filter(state_abbr__in=states).values('county', 'state_abbr').distinct().order_by('county')
            return JsonResponse({'counties': list(counties)})

        elif action == 'load_cities':
            counties = request.GET.getlist('counties[]') # Format: "StateAbbr|County"
            # Parse composite keys

            # This is complex to filter by composite key efficiently in simple Django ORM without Q objects loop
            # Let's simple filter by county name if unique enough, OR better, iterate.
            # actually we can filter by county__in list, but counties might duplicate across states.
            # Safe way:
            from django.db.models import Q
            q = Q()
            for item in counties:
                try:
                    sa, co = item.split('|', 1)
                    q |= Q(state_abbr=sa, county=co)
                except ValueError:
                    continue

            if not q:
                return JsonResponse({'cities': []})

            cities = Location.objects.filter(q).values('id', 'city', 'county', 'state_abbr').distinct().order_by('city')
            return JsonResponse({'cities': list(cities)})

        if action == 'list_pages':
            try:
                config = get_object_or_404(SEOConfig, project_id=project_id)

                # Fetch pages (Assuming hierarchy from root)
                if not config.root_page_id:
                     return JsonResponse({'pages': []})

                # Fetch pages from Local DB
                pages = []
                states = GeneratedPage.objects.filter(project_id=project_id, level='state').order_by('location_key').prefetch_related('children__children')

                for st in states:
                    st_data = {
                        'id': st.id,
                        'wp_id': st.wp_post_id,
                        'title': st.title,
                        'description': st.description,
                        'status': st.status,
                        'slug': st.slug,
                        'type': 'state',
                        'children': []
                    }
                    for co in st.children.all(): # Ordered by default? model doesn't specify Meta ordering but index is there.
                        # We might want manual sort if needed, but iteration is fine.
                        co_data = {
                            'id': co.id,
                            'wp_id': co.wp_post_id,
                            'title': co.title,
                            'description': co.description,
                            'status': co.status,
                            'slug': co.slug,
                            'type': 'county',
                            'children': []
                        }
                        for ci in co.children.all():
                            ci_data = {
                                'id': ci.id,
                                'wp_id': ci.wp_post_id,
                                'title': ci.title,
                                'description': ci.description,
                                'status': ci.status,
                                'slug': ci.slug,
                                'type': 'city'
                            }
                            co_data['children'].append(ci_data)

                        # Sort counties/cities by title or key?
                        co_data['children'].sort(key=lambda x: x['title'])
                        st_data['children'].append(co_data)

                    st_data['children'].sort(key=lambda x: x['title'])
                    pages.append(st_data)

                return JsonResponse({'pages': pages})
            except Exception as e:
                return JsonResponse({'error': str(e)}) # Return 200 with error message to avoid console red noise

        return JsonResponse({'error': 'Invalid action'}, status=400)

    def post(self, request, project_id):
        # Handle Generation
        try:
            data = json.loads(request.body)
            action = data.get('action')
            config = get_object_or_404(SEOConfig, project_id=project_id)

            if action in ['preview', 'commit']:
                # Parse selection
                ids = data.get('ids', [])
                locations = []
                if ids:
                    locations = list(Location.objects.filter(id__in=ids))

                gen = SEOGenerator(config)
                dry_run = (action == 'preview')
                logs = gen.run(locations, dry_run=dry_run)
                return JsonResponse({'logs': logs, 'success': True})

            elif action == 'delete_page':
                page_id = data.get('page_id')
                if not page_id:
                    return JsonResponse({'error': "Missing page_id"}, status=400)

                # Find Local Page
                gp = get_object_or_404(GeneratedPage, id=page_id, project=config.project)
                wp_id = gp.wp_post_id

                # Delete from WP
                gen = SEOGenerator(config)
                conn = gen.get_db_connection()
                db = WPDB(conn=conn, prefix=config.table_prefix)
                count = db.delete_page_recursive(wp_id)
                conn.commit()
                conn.close()

                # Delete Local (Cascade handles children)
                gp.delete()

                return JsonResponse({'success': True, 'deleted_count': count})

            elif action == 'update_page_details':
                page_id = data.get('page_id')
                title = data.get('title')
                desc = data.get('description')
                status = data.get('status')

                if not page_id:
                    return JsonResponse({'error': "Missing page_id"}, status=400)

                gp = get_object_or_404(GeneratedPage, id=page_id, project=config.project)

                gen = SEOGenerator(config)
                conn = gen.get_db_connection()
                db = WPDB(conn=conn, prefix=config.table_prefix)

                try:
                    # 1. Update Self
                    if title:
                        gp.title = title
                    if desc:
                        gp.description = desc
                    if status:
                        gp.status = status
                    gp.save()

                    with conn.cursor() as cur:
                        if title:
                            cur.execute(f"UPDATE {db.t('posts')} SET post_title=%s WHERE ID=%s", (title, gp.wp_post_id))
                        if status:
                            cur.execute(f"UPDATE {db.t('posts')} SET post_status=%s WHERE ID=%s", (status, gp.wp_post_id))
                        if desc:
                            db.upsert_postmeta(post_id=gp.wp_post_id, meta_key="rank_math_description", meta_value=desc)

                    # 2. Recursive Status Update if Status Changed
                    if status:
                        # Helper to recurse
                        def update_children_status(parent_gp, new_stat):
                            children = parent_gp.children.all()
                            for child in children:
                                child.status = new_stat
                                child.save()
                                with conn.cursor() as cur:
                                    cur.execute(f"UPDATE {db.t('posts')} SET post_status=%s WHERE ID=%s", (new_stat, child.wp_post_id))
                                update_children_status(child, new_stat)

                        update_children_status(gp, status)

                    conn.commit()
                except Exception as e:
                    conn.rollback()
                    raise e
                finally:
                    conn.close()

                return JsonResponse({'success': True})
                # Let's add SQL here for simplicity or modify WPDB later?
                # Actually, I should use `db.t('posts')`.

                try:
                    with conn.cursor() as cur:
                        # Update Title
                        if title:
                            sql = f"UPDATE {db.t('posts')} SET post_title=%s WHERE ID=%s"
                            cur.execute(sql, (title, gp.wp_post_id))

                        # Update RankMath Description
                        if desc:
                            db.upsert_postmeta(post_id=gp.wp_post_id, meta_key="rank_math_description", meta_value=desc)

                    conn.commit()
                finally:
                    conn.close()

                return JsonResponse({'success': True})


        except Exception as e:
            return JsonResponse({'error': str(e), 'success': False}, status=500)

        return JsonResponse({'error': 'Invalid request'}, status=400)
