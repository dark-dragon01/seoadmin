
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple, List
import pymysql
from pymysql.connections import Connection
from .utils_gen import now_gmt, now_local

@dataclass
class WPDB:
    conn: Connection
    prefix: str

    def t(self, name: str) -> str:
        return f"{self.prefix}{name}"

    def get_page_by_slug_parent(self, slug: str, parent_id: int) -> Optional[Dict[str, Any]]:
        sql = (
            f"SELECT ID, post_parent, post_title, post_name "
            f"FROM {self.t('posts')} "
            f"WHERE post_type='page' AND post_status IN ('publish','draft','pending','private') "
            f"AND post_name=%s AND post_parent=%s "
            f"LIMIT 1"
        )
        with self.conn.cursor() as cur:
            cur.execute(sql, (slug, parent_id))
            return cur.fetchone()

    def insert_page(self, *, parent_id: int, slug: str, title: str, content: str, status: str, guid: str) -> int:
        sql = (
            f"INSERT INTO {self.t('posts')}"
            f" (post_author, post_date, post_date_gmt, post_content, post_title, post_excerpt,"
            f"  post_status, comment_status, ping_status, post_name, post_modified, post_modified_gmt,"
            f"  post_parent, guid, post_type)"
            f" VALUES"
            f" (1, %s, %s, %s, %s, '', %s, 'closed', 'closed', %s, %s, %s, %s, %s, 'page')"
        )
        now_l = now_local()
        now_g = now_gmt()
        with self.conn.cursor() as cur:
            cur.execute(sql, (now_l, now_g, content, title, status, slug, now_l, now_g, parent_id, guid))
            return int(cur.lastrowid)

    def update_page(self, *, page_id: int, title: str, content: str, status: str) -> None:
        sql = (
            f"UPDATE {self.t('posts')} "
            f"SET post_title=%s, post_content=%s, post_status=%s, post_modified=%s, post_modified_gmt=%s "
            f"WHERE ID=%s LIMIT 1"
        )
        now_l = now_local()
        now_g = now_gmt()
        with self.conn.cursor() as cur:
            cur.execute(sql, (title, content, status, now_l, now_g, page_id))

    def upsert_page(self, *, parent_id: int, slug: str, title: str, content: str, status: str, guid: str, unique_key: Optional[str] = None) -> Tuple[int, str]:
        page_id = None
        action = "created"

        # 1. Try to find by Unique Key (if provided)
        if unique_key:
            sql_meta = f"SELECT post_id FROM {self.t('postmeta')} WHERE meta_key='_seo_gen_id' AND meta_value=%s LIMIT 1"
            with self.conn.cursor() as cur:
                cur.execute(sql_meta, (unique_key,))
                row = cur.fetchone()
                if row:
                    page_id = int(row["post_id"])
                    action = "updated"

        # 2. Fallback: Try to find by Slug + Parent
        if not page_id:
            existing = self.get_page_by_slug_parent(slug, parent_id)
            if existing:
                page_id = int(existing["ID"])
                action = "updated"

        # 3. Perform Update or Insert
        if page_id:
            # We found it, so update it.
            # Note: This updates the SLUG to the new one if it changed.
            self.update_page_full(page_id=page_id, parent_id=parent_id, slug=slug, title=title, content=content, status=status)
        else:
            page_id = self.insert_page(parent_id=parent_id, slug=slug, title=title, content=content, status=status, guid=guid)
            action = "created"

        # 4. Ensure Unique Key is set
        if unique_key:
            self.upsert_postmeta(post_id=page_id, meta_key='_seo_gen_id', meta_value=unique_key)

        return page_id, action

    def update_page_full(self, *, page_id: int, parent_id: int, slug: str, title: str, content: str, status: str) -> None:
        sql = (
            f"UPDATE {self.t('posts')} "
            f"SET post_title=%s, post_content=%s, post_status=%s, post_name=%s, post_parent=%s, post_modified=%s, post_modified_gmt=%s "
            f"WHERE ID=%s LIMIT 1"
        )
        now_l = now_local()
        now_g = now_gmt()
        with self.conn.cursor() as cur:
            cur.execute(sql, (title, content, status, slug, parent_id, now_l, now_g, page_id))

    def upsert_postmeta(self, *, post_id: int, meta_key: str, meta_value: str) -> None:
        sel = f"SELECT meta_id FROM {self.t('postmeta')} WHERE post_id=%s AND meta_key=%s LIMIT 1"
        ins = f"INSERT INTO {self.t('postmeta')} (post_id, meta_key, meta_value) VALUES (%s,%s,%s)"
        upd = f"UPDATE {self.t('postmeta')} SET meta_value=%s WHERE meta_id=%s LIMIT 1"
        with self.conn.cursor() as cur:
            cur.execute(sel, (post_id, meta_key))
            row = cur.fetchone()
            if row and row.get("meta_id"):
                cur.execute(upd, (meta_value, int(row["meta_id"])))
            else:
                cur.execute(ins, (post_id, meta_key, meta_value))

    def get_children(self, page_id: int) -> List[Dict[str, Any]]:
        sql = (
            f"SELECT ID, post_title, post_name, post_type "
            f"FROM {self.t('posts')} "
            f"WHERE post_parent=%s AND post_type='page'"
        )
        with self.conn.cursor() as cur:
            cur.execute(sql, (page_id,))
            return cur.fetchall()

    def delete_page_recursive(self, page_id: int) -> int:
        count = 0
        # 1. Get children
        children = self.get_children(page_id)
        for child in children:
            count += self.delete_page_recursive(child["ID"])

        # 2. Delete Meta
        sql_meta = f"DELETE FROM {self.t('postmeta')} WHERE post_id=%s"
        with self.conn.cursor() as cur:
            cur.execute(sql_meta, (page_id,))

        # 3. Delete Self
        sql_del = f"DELETE FROM {self.t('posts')} WHERE ID=%s"
        with self.conn.cursor() as cur:
             cur.execute(sql_del, (page_id,))
             count += 1

        return count

    def get_generated_pages(self, root_id: int) -> List[Dict[str, Any]]:
        """
        Fetch hierarchy starting from root.
        This is a simplified fetch: getting immediate children of root (States),
        then their children (Counties), then theirs (Cities).
        For deep trees, this might need optimization or just fetching all pages under root path.
        """
        # Fetch states (children of root)
        states = self.get_children(root_id)
        for state in states:
            state['type'] = 'state'
            state['children'] = []

            # Fetch counties
            counties = self.get_children(state['ID'])
            for county in counties:
                county['type'] = 'county'
                county['children'] = []

                # Fetch cities (limit to avoid massive payload? Or maybe user wants all)
                # User asked to list them.
                cities = self.get_children(county['ID'])
                for city in cities:
                    city['type'] = 'city'

                county['children'] = cities

            state['children'] = counties

        return states


def connect(host, user, password, database, port, charset) -> Connection:
    return pymysql.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        port=port,
        charset=charset,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
