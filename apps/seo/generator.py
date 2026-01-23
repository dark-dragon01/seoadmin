
from typing import List, Dict, Tuple
from collections import defaultdict
from .models import SEOConfig, Location, GeneratedPage
from .generator_db import WPDB, connect
from .utils_gen import build_slug, parse_templates, render_template, slug, html_ul

class SEOGenerator:
    def __init__(self, config: SEOConfig):
        self.config = config
        self.log_messages = []

    def log(self, msg):
        self.log_messages.append(f"[{self.config.project.name}] {msg}")

    def get_db_connection(self):
        return connect(
            host=self.config.db_host,
            user=self.config.db_user,
            password=self.config.db_password,
            database=self.config.db_name,
            port=self.config.db_port,
            charset=self.config.db_charset
        )

    def run(self, selected_locations: List[Location], dry_run: bool = True):
        """
        Main execution method.
        selected_locations: List of Location objects to generate pages for.
        dry_run: If True, do not commit to DB.
        """
        self.log(f"Starting generation. Dry Run: {dry_run}")
        self.log(f"Selected {len(selected_locations)} locations.")

        if not selected_locations:
             self.log("No locations selected.")
             return self.log_messages

        # Group data
        states: Dict[str, str] = {}
        counties_by_state: Dict[str, set[str]] = defaultdict(set)
        cities_by_state_county: Dict[Tuple[str, str], set[str]] = defaultdict(set)

        for loc in selected_locations:
            states[loc.state_abbr] = loc.state
            counties_by_state[loc.state_abbr].add(loc.county)
            cities_by_state_county[(loc.state_abbr, loc.county)].add(loc.city)

        # Parse templates
        templates = parse_templates(self.config.content_template)

        # Validate Templates
        for k in ("STATE", "COUNTY", "CITY"):
            if k not in templates:
                self.log(f"ERROR: Template missing required block: [{k}]")
                return self.log_messages

        try:
            conn = self.get_db_connection()
            db = WPDB(conn=conn, prefix=self.config.table_prefix)

            state_id: Dict[str, int] = {}
            state_objs = {}
            county_id: Dict[Tuple[str, str], int] = {}
            county_objs = {}

            # --- STATE PAGES ---
            for abbr in sorted(states.keys()):
                state_name = states[abbr]
                st_slug = build_slug(
                    self.config.state_slug_pattern,
                    state_abbr=abbr,
                    state_slug=abbr,
                    county_slug="",
                    city_slug="",
                )

                # Build county links for this state (only for selected counties)
                # Note: original script showed ALL counties in CSV. Here we show selected ones?
                # Or we should query DB for all counties if we want complete links.
                # For now, let's use the selected ones to be consistent with "Generation".
                county_links = [
                    (
                        f"/{self.config.base_path}/{abbr}/{slug(c)}/",
                        c,
                    )
                    for c in sorted(counties_by_state[abbr])
                ]

                ctx = {
                    "state": state_name,
                    "state_abbr": abbr,
                    "county": "",
                    "city": "",
                    "COUNTY_LINKS": html_ul(county_links),
                }

                title = render_template(templates["STATE"].get("title"), ctx)
                content = render_template(templates["STATE"].get("content"), ctx)
                description = render_template(templates["STATE"].get("description"), ctx)

                guid = f"{self.config.site_url.rstrip('/')}/{self.config.base_path.strip('/')}/{st_slug}/"

                if dry_run:
                    self.log(f"[DRY] STATE {abbr} ({st_slug})")
                    state_id[abbr] = -1
                else:
                    unique_key = f"seo_state_{abbr}" if self.config.update_slugs else None
                    pid, action = db.upsert_page(
                        parent_id=self.config.root_page_id,
                        slug=st_slug,
                        title=title,
                        content=content,
                        status=self.config.publish_status,
                        guid=guid,
                        unique_key=unique_key
                    )
                    db.upsert_postmeta(
                        post_id=pid,
                        meta_key="rank_math_description",
                        meta_value=description,
                    )
                    state_id[abbr] = pid
                    self.log(f"[{action.upper()}] STATE {abbr} -> {pid}")

                    # Local Save
                    gp, _ = GeneratedPage.objects.update_or_create(
                        project=self.config.project,
                        location_key=abbr,
                        defaults={
                            'level': 'state',
                            'wp_post_id': pid,
                            'slug': st_slug,
                            'title': title,
                            'description': description,
                            'parent': None
                        }
                    )
                    state_objs[abbr] = gp

            # --- COUNTY PAGES ---
            for abbr in sorted(states.keys()):
                parent = state_id.get(abbr)
                # If we didn't create it (e.g. it existed or we are in a partial run where we didn't select state gen?),
                # we need to find it.
                if not dry_run and (not parent or parent <= 0):
                     row = db.get_page_by_slug_parent(slug(abbr), self.config.root_page_id)
                     if row:
                         parent = int(row["ID"])
                         state_id[abbr] = parent
                     else:
                         self.log(f"eRROR: Missing state page for {abbr}, skipping counties.")
                         continue

                for county in sorted(counties_by_state[abbr]):
                     c_slug = build_slug(
                        self.config.county_slug_pattern,
                        state_abbr=abbr,
                        state_slug=abbr,
                        county_slug=slug(county),
                        city_slug="",
                    )

                     city_links = []
                     for city in sorted(cities_by_state_county[(abbr, county)]):
                         city_slug_value = build_slug(
                            self.config.city_slug_pattern,
                            state_abbr=abbr,
                            state_slug=abbr,
                            county_slug=slug(county),
                            city_slug=slug(city),
                        )
                         city_links.append(
                            (
                                f"/{self.config.base_path}/{abbr}/{slug(county)}/{city_slug_value}/",
                                city,
                            )
                        )

                     ctx = {
                        "state": states[abbr],
                        "state_abbr": abbr,
                        "county": county,
                        "city": "",
                        "CITY_LINKS": html_ul(city_links),
                        "STATE_URL": f"/{self.config.base_path}/{abbr}/",
                    }

                     title = render_template(templates["COUNTY"].get("title"), ctx)
                     content = render_template(templates["COUNTY"].get("content"), ctx)
                     description = render_template(templates["COUNTY"].get("description"), ctx)

                     guid = f"{self.config.site_url.rstrip('/')}/{self.config.base_path.strip('/')}/{abbr}/{c_slug}/"

                     if dry_run:
                        self.log(f"[DRY] COUNTY {county} ({c_slug})")
                        county_id[(abbr, county)] = -1
                     else:
                        unique_key = f"seo_county_{abbr}_{slug(county)}" if self.config.update_slugs else None
                        pid, action = db.upsert_page(
                            parent_id=parent,
                            slug=c_slug,
                            title=title,
                            content=content,
                            status=self.config.publish_status,
                            guid=guid,
                            unique_key=unique_key
                        )
                        db.upsert_postmeta(
                            post_id=pid,
                            meta_key="rank_math_description",
                            meta_value=description,
                        )
                        county_id[(abbr, county)] = pid
                        self.log(f"[{action.upper()}] COUNTY {county} -> {pid}")

                        # Local Save
                        parent_gp = state_objs.get(abbr)
                        if not parent_gp:
                             parent_gp = GeneratedPage.objects.filter(project=self.config.project, location_key=abbr).first()

                        gp, _ = GeneratedPage.objects.update_or_create(
                            project=self.config.project,
                            location_key=f"{abbr}|{county}",
                            defaults={
                                'level': 'county',
                                'wp_post_id': pid,
                                'slug': c_slug,
                                'title': title,
                                'description': description,
                                'parent': parent_gp
                            }
                        )
                        county_objs[(abbr, county)] = gp

            # --- CITY PAGES ---
            for (abbr, county), cities in sorted(cities_by_state_county.items()):
                # Resolve Parents
                st_parent = state_id.get(abbr)
                if not dry_run and (not st_parent or st_parent <=0):
                     # fetch
                     row = db.get_page_by_slug_parent(slug(abbr), self.config.root_page_id)
                     if row:
                         st_parent = int(row["ID"])

                c_parent = county_id.get((abbr, county))
                if not dry_run and (not c_parent or c_parent <= 0):
                    if not st_parent:
                         self.log(f"Skipping cities for {county}, {abbr} - State parent not found.")
                         continue
                    row = db.get_page_by_slug_parent(slug(county), st_parent)
                    if row:
                        c_parent = int(row["ID"])

                if not dry_run and (not c_parent):
                     self.log(f"Skipping cities for {county}, {abbr} - County parent not found.")
                     continue

                for city in sorted(cities):
                    city_slug_final = build_slug(
                        self.config.city_slug_pattern,
                        state_abbr=abbr,
                        state_slug=abbr,
                        county_slug=slug(county),
                        city_slug=slug(city),
                    )

                    # Internal Linking: Get other cities in the same county
                    nearby_links = []
                    # Get up to 10 random other cities in this county
                    other_cities = [c for c in cities if c != city]
                    import random
                    if len(other_cities) > 10:
                        selected_others = random.sample(other_cities, 10)
                    else:
                        selected_others = other_cities

                    for oc in sorted(selected_others):
                        oc_slug = build_slug(
                            self.config.city_slug_pattern,
                            state_abbr=abbr,
                            state_slug=abbr,
                            county_slug=slug(county),
                            city_slug=slug(oc),
                        )
                        nearby_links.append((
                            f"/{self.config.base_path}/{abbr}/{slug(county)}/{oc_slug}/",
                            oc
                        ))

                    ctx = {
                        "state": states[abbr],
                        "state_abbr": abbr,
                        "county": county,
                        "city": city,
                        "NEARBY_CITIES": html_ul(nearby_links) if nearby_links else "",
                        "COUNTY_URL": f"/{self.config.base_path}/{abbr}/{slug(county)}/",
                    }

                    title = render_template(templates["CITY"].get("title"), ctx)
                    content = render_template(templates["CITY"].get("content"), ctx)
                    description = render_template(templates["CITY"].get("description"), ctx)

                    guid = f"{self.config.site_url.rstrip('/')}/{self.config.base_path.strip('/')}/{abbr}/{slug(county)}/{city_slug_final}/"

                    if dry_run:
                        self.log(f"[DRY] CITY {city} ({city_slug_final})")
                    else:
                        unique_key = f"seo_city_{abbr}_{slug(county)}_{slug(city)}" if self.config.update_slugs else None
                        pid, action = db.upsert_page(
                            parent_id=c_parent,
                            slug=city_slug_final,
                            title=title,
                            content=content,
                            status=self.config.publish_status,
                            guid=guid,
                            unique_key=unique_key
                        )
                        db.upsert_postmeta(
                            post_id=pid,
                            meta_key="rank_math_description",
                            meta_value=description,
                        )
                        self.log(f"[{action.upper()}] CITY {city} -> {pid}")

                        # Local Save
                        parent_gp = county_objs.get((abbr, county))
                        if not parent_gp:
                             parent_gp = GeneratedPage.objects.filter(project=self.config.project, location_key=f"{abbr}|{county}").first()

                        GeneratedPage.objects.update_or_create(
                            project=self.config.project,
                            location_key=f"{abbr}|{county}|{city}",
                            defaults={
                                'level': 'city',
                                'wp_post_id': pid,
                                'slug': city_slug_final,
                                'title': title,
                                'description': description,
                                'parent': parent_gp
                            }
                        )

            if not dry_run:
                conn.commit()
                self.log("Changes committed to database.")

            conn.close()

        except Exception as e:
            self.log(f"CRITICAL ERROR: {str(e)}")
            import traceback
            self.log(traceback.format_exc())

        return self.log_messages
