--
-- PostgreSQL database cluster dump
--

\restrict jNNaHA7BYJ2kkLgHykb27wYzAeNRjRUi5y2hBkhXgrRCRI610Ps1lhuXIKbxBv3

SET default_transaction_read_only = off;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

--
-- User Configurations
--


\unrestrict jNNaHA7BYJ2kkLgHykb27wYzAeNRjRUi5y2hBkhXgrRCRI610Ps1lhuXIKbxBv3

--
-- Databases
--

--
-- Database "template1" dump
--

--
-- PostgreSQL database dump
--

\restrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo

-- Dumped from database version 16.11 (Debian 16.11-1.pgdg13+1)
-- Dumped by pg_dump version 16.11 (Debian 16.11-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

UPDATE pg_catalog.pg_database SET datistemplate = false WHERE datname = 'template1';
DROP DATABASE template1;
--
-- Name: template1; Type: DATABASE; Schema: -; Owner: -
--

CREATE DATABASE template1 WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.utf8';


\unrestrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo
\connect template1
\restrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: DATABASE template1; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON DATABASE template1 IS 'default template for new databases';


--
-- Name: template1; Type: DATABASE PROPERTIES; Schema: -; Owner: -
--

ALTER DATABASE template1 IS_TEMPLATE = true;


\unrestrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo
\connect template1
\restrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- PostgreSQL database dump complete
--

\unrestrict AeMch7VEsrGkcjpv1W1ghRdLBckXikANLchqzTMU9jfHud8QDfo3B9J3D5cggXo

--
-- Database "jooya_db" dump
--

--
-- PostgreSQL database dump
--

\restrict MLxmCFnIk634W3U4e27uT49e6RVL6kz2uKS76yUbuSlcMbvHtNKED6NmGlh1ziw

-- Dumped from database version 16.11 (Debian 16.11-1.pgdg13+1)
-- Dumped by pg_dump version 16.11 (Debian 16.11-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: jooya_db; Type: DATABASE; Schema: -; Owner: -
--

CREATE DATABASE jooya_db WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.utf8';


\unrestrict MLxmCFnIk634W3U4e27uT49e6RVL6kz2uKS76yUbuSlcMbvHtNKED6NmGlh1ziw
\connect jooya_db
\restrict MLxmCFnIk634W3U4e27uT49e6RVL6kz2uKS76yUbuSlcMbvHtNKED6NmGlh1ziw

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: errorcategory; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.errorcategory AS ENUM (
    'NETWORK',
    'ROBOTS',
    'TIMEOUT',
    'HTTP_ERROR',
    'DNS',
    'INVALID_MIME',
    'UNEXPECTED'
);


--
-- Name: frontierstatus; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.frontierstatus AS ENUM (
    'PENDING',
    'SCHEDULED',
    'IN_PROGRESS',
    'DONE',
    'FAILED',
    'SKIPPED_ROBOTS'
);


--
-- Name: taskkind; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.taskkind AS ENUM (
    'PAGE',
    'SITEMAP_INDEX',
    'SITEMAP_URLSET'
);


--
-- Name: sourcekind; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.sourcekind AS ENUM (
    'WEBSITE',
    'RSS',
    'API'
);


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: crawl_error_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.crawl_error_logs (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    status_code integer,
    error_message text,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    worker_id integer
);


--
-- Name: TABLE crawl_error_logs; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.crawl_error_logs IS 'لاگ خطاهای خزش.';


--
-- Name: crawl_error_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.crawl_error_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: crawl_error_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.crawl_error_logs_id_seq OWNED BY public.crawl_error_logs.id;


--
-- Name: crawl_queue_archive; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.crawl_queue_archive (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    legacy_status character varying(20) NOT NULL,
    frontier_status public.frontierstatus,
    priority integer DEFAULT 0 NOT NULL,
    scheduled_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    last_attempt_at timestamp with time zone,
    error_count integer DEFAULT 0 NOT NULL,
    archived_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: TABLE crawl_queue_archive; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.crawl_queue_archive IS 'Legacy crawl_queue rows archived after urls_frontier migration.';


--
-- Name: crawl_queue_archive_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.crawl_queue_archive_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: crawl_queue_archive_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.crawl_queue_archive_id_seq OWNED BY public.crawl_queue_archive.id;


--
-- Name: crawled_pages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.crawled_pages (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    status_code integer NOT NULL,
    title character varying(512),
    content_preview text,
    fetched_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: TABLE crawled_pages; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.crawled_pages IS 'اطلاعات پایه‌ای صفحات خزیده‌شده.';


--
-- Name: crawled_pages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.crawled_pages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: crawled_pages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.crawled_pages_id_seq OWNED BY public.crawled_pages.id;


--
-- Name: domain_crawl_policy; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.domain_crawl_policy (
    id integer NOT NULL,
    domain character varying(255) NOT NULL,
    min_delay_ms integer DEFAULT 1000 NOT NULL,
    last_crawled_at timestamp with time zone,
    next_allowed_at timestamp with time zone,
    daily_limit integer DEFAULT 10000 NOT NULL,
    crawled_today integer DEFAULT 0 NOT NULL
);


--
-- Name: TABLE domain_crawl_policy; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.domain_crawl_policy IS 'کنترل نرخ خزش هر دامنه (crawl politeness).';


--
-- Name: domain_crawl_policy_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.domain_crawl_policy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: domain_crawl_policy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.domain_crawl_policy_id_seq OWNED BY public.domain_crawl_policy.id;


--
-- Name: outbound_links; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.outbound_links (
    id integer NOT NULL,
    target_url character varying(2048) NOT NULL,
    is_internal boolean DEFAULT true NOT NULL,
    discovered_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    source_page_id integer NOT NULL
);


--
-- Name: TABLE outbound_links; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.outbound_links IS 'لینک‌های خروجی هر صفحه (برای گراف وب / PageRank و ...).';


--
-- Name: outbound_links_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.outbound_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: outbound_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.outbound_links_id_seq OWNED BY public.outbound_links.id;


--
-- Name: page_metadata; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.page_metadata (
    id integer NOT NULL,
    html_length integer,
    text_length integer,
    link_count integer DEFAULT 0 NOT NULL,
    language character varying(16),
    hash_text character varying(64),
    hash_html character varying(64),
    extractor_version character varying(32),
    canonical_url character varying(2048),
    keywords jsonb,
    is_feed boolean DEFAULT false NOT NULL,
    content_score integer,
    content_quality character varying(8),
    word_count integer,
    longest_block integer,
    link_density double precision,
    short_word_ratio double precision,
    repetition_penalty double precision,
    unique_word_ratio double precision,
    unique_word_ratio_norm double precision,
    unique_word_ratio_raw double precision,
    boilerplate_ratio double precision,
    is_feed_or_category boolean DEFAULT false NOT NULL,
    skip_indexing boolean DEFAULT false NOT NULL,
    page_id integer NOT NULL
);


--
-- Name: TABLE page_metadata; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.page_metadata IS 'متادیتا و مشخصات تحلیلی صفحات.';

ALTER TABLE ONLY public.page_metadata
    ADD COLUMN IF NOT EXISTS near_dup_fingerprint character varying(16),
    ADD COLUMN IF NOT EXISTS page_domain character varying(255),
    ADD COLUMN IF NOT EXISTS source_id integer,
    ADD COLUMN IF NOT EXISTS is_exact_duplicate boolean DEFAULT false NOT NULL,
    ADD COLUMN IF NOT EXISTS is_near_duplicate boolean DEFAULT false NOT NULL,
    ADD COLUMN IF NOT EXISTS duplicate_of_page_id integer,
    ADD COLUMN IF NOT EXISTS near_dup_score double precision;


--
-- Name: page_metadata_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.page_metadata_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: page_metadata_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.page_metadata_id_seq OWNED BY public.page_metadata.id;


--
-- Name: robots_cache; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.robots_cache (
    id integer NOT NULL,
    host character varying(255) NOT NULL,
    robots_txt text,
    fetched_at timestamp with time zone,
    expires_at timestamp with time zone,
    crawl_delay integer,
    is_valid boolean DEFAULT true,
    parse_error text
);


--
-- Name: robots_cache_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.robots_cache_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: robots_cache_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.robots_cache_id_seq OWNED BY public.robots_cache.id;


--
-- Name: source_stats; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.source_stats (
    id integer NOT NULL,
    source_id integer,
    total_discovered_urls integer DEFAULT 0,
    total_scheduled_urls integer DEFAULT 0,
    total_failed_urls integer DEFAULT 0,
    success_rate double precision,
    last_success_at timestamp with time zone,
    last_failure_at timestamp with time zone,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: source_stats_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.source_stats_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: source_stats_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.source_stats_id_seq OWNED BY public.source_stats.id;


--
-- Name: sources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sources (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    kind public.sourcekind NOT NULL,
    seed_url character varying(2048) NOT NULL,
    sitemap_url character varying(2048),
    language character varying(10),
    category character varying(50),
    priority integer DEFAULT 0,
    is_active boolean DEFAULT true,
    crawl_policy jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);


--
-- Name: sources_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sources_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sources_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sources_id_seq OWNED BY public.sources.id;


--
-- Name: urls_frontier; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.urls_frontier (
    id integer NOT NULL,
    url text NOT NULL,
    source_id integer NOT NULL,
    depth integer DEFAULT 0,
    priority integer DEFAULT 0,
    status public.frontierstatus DEFAULT 'PENDING'::public.frontierstatus,
    task_kind public.taskkind DEFAULT 'PAGE'::public.taskkind NOT NULL,
    scheduled_for timestamp with time zone,
    last_scheduled_at timestamp with time zone,
    fail_count integer DEFAULT 0,
    last_http_status integer,
    last_error_code character varying(50),
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    error_category public.errorcategory
);


-- Name: crawl_queue; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.crawl_queue AS
SELECT
    f.id,
    f.url,
    CASE
        WHEN f.status = 'SCHEDULED'::public.frontierstatus THEN 'pending'::text
        WHEN f.status = 'IN_PROGRESS'::public.frontierstatus THEN 'processing'::text
        WHEN f.status = 'DONE'::public.frontierstatus THEN 'done'::text
        WHEN f.status = 'FAILED'::public.frontierstatus THEN 'error'::text
    END AS status,
    f.priority,
    COALESCE(f.scheduled_for, f.created_at) AS scheduled_at,
    f.updated_at AS last_attempt_at,
    COALESCE(f.fail_count, 0) AS error_count
FROM public.urls_frontier f;


--
--
-- Name: frontier_url_sources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.frontier_url_sources (
    frontier_id integer NOT NULL,
    source_id integer NOT NULL,
    discovered_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: urls_frontier_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.urls_frontier_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: urls_frontier_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.urls_frontier_id_seq OWNED BY public.urls_frontier.id;


--
-- Name: crawl_error_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawl_error_logs ALTER COLUMN id SET DEFAULT nextval('public.crawl_error_logs_id_seq'::regclass);


--
-- Name: crawl_queue_archive id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawl_queue_archive ALTER COLUMN id SET DEFAULT nextval('public.crawl_queue_archive_id_seq'::regclass);


--
-- Name: crawled_pages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawled_pages ALTER COLUMN id SET DEFAULT nextval('public.crawled_pages_id_seq'::regclass);


--
-- Name: domain_crawl_policy id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.domain_crawl_policy ALTER COLUMN id SET DEFAULT nextval('public.domain_crawl_policy_id_seq'::regclass);


--
-- Name: outbound_links id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbound_links ALTER COLUMN id SET DEFAULT nextval('public.outbound_links_id_seq'::regclass);


--
-- Name: page_metadata id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.page_metadata ALTER COLUMN id SET DEFAULT nextval('public.page_metadata_id_seq'::regclass);


--
-- Name: robots_cache id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.robots_cache ALTER COLUMN id SET DEFAULT nextval('public.robots_cache_id_seq'::regclass);


--
-- Name: source_stats id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.source_stats ALTER COLUMN id SET DEFAULT nextval('public.source_stats_id_seq'::regclass);


--
-- Name: sources id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sources ALTER COLUMN id SET DEFAULT nextval('public.sources_id_seq'::regclass);


--
-- Name: urls_frontier id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.urls_frontier ALTER COLUMN id SET DEFAULT nextval('public.urls_frontier_id_seq'::regclass);


--
-- Name: crawl_error_logs crawl_error_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawl_error_logs
    ADD CONSTRAINT crawl_error_logs_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue_archive crawl_queue_archive_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawl_queue_archive
    ADD CONSTRAINT crawl_queue_archive_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue_archive crawl_queue_archive_url_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawl_queue_archive
    ADD CONSTRAINT crawl_queue_archive_url_key UNIQUE (url, archived_at);


--
-- Name: crawled_pages crawled_pages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawled_pages
    ADD CONSTRAINT crawled_pages_pkey PRIMARY KEY (id);


--
-- Name: crawled_pages crawled_pages_url_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crawled_pages
    ADD CONSTRAINT crawled_pages_url_key UNIQUE (url);


--
-- Name: domain_crawl_policy domain_crawl_policy_domain_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.domain_crawl_policy
    ADD CONSTRAINT domain_crawl_policy_domain_key UNIQUE (domain);


--
-- Name: domain_crawl_policy domain_crawl_policy_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.domain_crawl_policy
    ADD CONSTRAINT domain_crawl_policy_pkey PRIMARY KEY (id);


--
-- Name: outbound_links outbound_links_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_pkey PRIMARY KEY (id);


--
-- Name: outbound_links outbound_links_unique_edge; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_unique_edge UNIQUE (source_page_id, target_url);


--
-- Name: page_metadata page_metadata_page_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_page_id_key UNIQUE (page_id);


--
ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT chk_page_metadata_near_dup_fields CHECK (((is_near_duplicate = false) OR ((near_dup_fingerprint IS NOT NULL) AND (near_dup_score IS NOT NULL))));

-- Name: page_metadata page_metadata_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_pkey PRIMARY KEY (id);


--
-- Name: robots_cache robots_cache_host_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.robots_cache
    ADD CONSTRAINT robots_cache_host_key UNIQUE (host);


--
-- Name: robots_cache robots_cache_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.robots_cache
    ADD CONSTRAINT robots_cache_pkey PRIMARY KEY (id);


--
-- Name: source_stats source_stats_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_pkey PRIMARY KEY (id);


--
-- Name: source_stats source_stats_source_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_source_id_key UNIQUE (source_id);


--
-- Name: sources sources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sources
    ADD CONSTRAINT sources_pkey PRIMARY KEY (id);


--
-- Name: frontier_url_sources frontier_url_sources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.frontier_url_sources
    ADD CONSTRAINT frontier_url_sources_pkey PRIMARY KEY (frontier_id, source_id);


--
-- Name: urls_frontier uq_frontier_url_source; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT uq_frontier_url_source UNIQUE (url, task_kind);


--
-- Name: urls_frontier urls_frontier_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT urls_frontier_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue_scheduled_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX crawl_queue_archive_scheduled_at_idx ON public.crawl_queue_archive USING btree (scheduled_at);


--
-- Name: idx_crawl_error_url_2f377e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawl_error_url_2f377e ON public.crawl_error_logs USING btree (url);


--
-- Name: idx_crawl_error_url_31789c; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawl_error_url_31789c ON public.crawl_error_logs USING btree (url, "timestamp");


--
-- Name: idx_crawl_queue_priorit_2868b4; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawl_queue_archive_priorit_2868b4 ON public.crawl_queue_archive USING btree (priority);


--
-- Name: idx_crawl_queue_archive_status_1263cf; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawl_queue_archive_status_1263cf ON public.crawl_queue_archive USING btree (legacy_status);


--
-- Name: idx_crawl_queue_archive_status_cefda8; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawl_queue_archive_status_cefda8 ON public.crawl_queue_archive USING btree (legacy_status, priority);


--
-- Name: idx_crawled_pag_url_1fdf8c; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawled_pag_url_1fdf8c ON public.crawled_pages USING btree (url);


--
-- Name: idx_crawled_pag_url_953884; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_crawled_pag_url_953884 ON public.crawled_pages USING btree (url, fetched_at);


--
-- Name: idx_domain_craw_domain_d0346d; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_domain_craw_domain_d0346d ON public.domain_crawl_policy USING btree (domain);


--
-- Name: idx_frontier_dequeue; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_frontier_dequeue ON public.urls_frontier USING btree (status, scheduled_for, priority DESC, id);


--
-- Name: idx_frontier_source_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_frontier_source_status ON public.urls_frontier USING btree (source_id, status);


--
-- Name: idx_frontier_url_sources_source_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_frontier_url_sources_source_id ON public.frontier_url_sources USING btree (source_id, discovered_at DESC);


--
-- Name: idx_outbound_li_target__1170f8; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_outbound_li_target__1170f8 ON public.outbound_links USING btree (target_url);


--
-- Name: idx_page_metada_canonic_c4005e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_canonic_c4005e ON public.page_metadata USING btree (canonical_url);


--
-- Name: idx_page_metada_content_aff1c3; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_content_aff1c3 ON public.page_metadata USING btree (content_quality);


--
-- Name: idx_page_metada_extract_e30ffc; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_extract_e30ffc ON public.page_metadata USING btree (extractor_version);


--
-- Name: idx_page_metada_hash_ht_3dd935; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_hash_ht_3dd935 ON public.page_metadata USING btree (hash_html);


--
-- Name: idx_page_metada_hash_te_23f560; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_hash_te_23f560 ON public.page_metadata USING btree (hash_text);


--
-- Name: idx_page_metada_hash_te_f03086; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_hash_te_f03086 ON public.page_metadata USING btree (hash_text, hash_html);


--
-- Name: idx_page_metada_is_feed_3f962e; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_is_feed_3f962e ON public.page_metadata USING btree (is_feed_or_category);


--
-- Name: idx_page_metada_is_feed_b20d83; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_is_feed_b20d83 ON public.page_metadata USING btree (is_feed);


--
-- Name: idx_page_metada_languag_d50462; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_languag_d50462 ON public.page_metadata USING btree (language);


--
-- Name: idx_page_metada_skip_in_8c8b88; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metada_skip_in_8c8b88 ON public.page_metadata USING btree (skip_indexing);


--
-- Name: idx_page_metadata_content_quality; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_content_quality ON public.page_metadata USING btree (content_quality);


--
-- Name: idx_page_metadata_is_feed; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_is_feed ON public.page_metadata USING btree (is_feed);


--
-- Name: idx_page_metadata_language; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_language ON public.page_metadata USING btree (language);


--
-- Name: idx_page_metadata_skip_indexing; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_skip_indexing ON public.page_metadata USING btree (skip_indexing);


--
-- Name: page_metadata_canonical_url_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX page_metadata_canonical_url_idx ON public.page_metadata USING btree (canonical_url);


--
-- Name: page_metadata_hash_html_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX page_metadata_hash_html_idx ON public.page_metadata USING btree (hash_html);


--
-- Name: page_metadata_hash_text_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX page_metadata_hash_text_idx ON public.page_metadata USING btree (hash_text);


--
-- Name: page_metadata_skip_indexing_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX page_metadata_skip_indexing_idx ON public.page_metadata USING btree (skip_indexing);

-- Name: uq_page_metadata_hash_text_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_page_metadata_hash_text_active ON public.page_metadata USING btree (hash_text) WHERE ((skip_indexing = false) AND (hash_text IS NOT NULL));

-- Name: idx_page_metadata_near_dup_fingerprint; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_near_dup_fingerprint ON public.page_metadata USING btree (near_dup_fingerprint);

-- Name: idx_page_metadata_duplicate_of_page_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_page_metadata_duplicate_of_page_id ON public.page_metadata USING btree (duplicate_of_page_id);


--
-- Name: outbound_links outbound_links_source_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_source_page_id_fkey FOREIGN KEY (source_page_id) REFERENCES public.crawled_pages(id) ON DELETE CASCADE;


--
-- Name: page_metadata page_metadata_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_page_id_fkey FOREIGN KEY (page_id) REFERENCES public.crawled_pages(id) ON DELETE CASCADE;


--
-- Name: source_stats source_stats_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.sources(id);


--
-- Name: frontier_url_sources frontier_url_sources_frontier_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.frontier_url_sources
    ADD CONSTRAINT frontier_url_sources_frontier_id_fkey FOREIGN KEY (frontier_id) REFERENCES public.urls_frontier(id) ON DELETE CASCADE;


--
-- Name: frontier_url_sources frontier_url_sources_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.frontier_url_sources
    ADD CONSTRAINT frontier_url_sources_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.sources(id) ON DELETE CASCADE;


--
-- Name: urls_frontier urls_frontier_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT urls_frontier_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.sources(id);


--
-- PostgreSQL database dump complete
--

\unrestrict MLxmCFnIk634W3U4e27uT49e6RVL6kz2uKS76yUbuSlcMbvHtNKED6NmGlh1ziw

--
-- Database "postgres" dump
--

--
-- PostgreSQL database dump
--

\restrict 3Hf9dKU8GMIebah7htF4FuZAzYthKmnSgLeTb7UamL5BuoOszEE0T8c6mKrjkzL

-- Dumped from database version 16.11 (Debian 16.11-1.pgdg13+1)
-- Dumped by pg_dump version 16.11 (Debian 16.11-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

DROP DATABASE postgres;
--
-- Name: postgres; Type: DATABASE; Schema: -; Owner: -
--

CREATE DATABASE postgres WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.utf8';


\unrestrict 3Hf9dKU8GMIebah7htF4FuZAzYthKmnSgLeTb7UamL5BuoOszEE0T8c6mKrjkzL
\connect postgres
\restrict 3Hf9dKU8GMIebah7htF4FuZAzYthKmnSgLeTb7UamL5BuoOszEE0T8c6mKrjkzL

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: DATABASE postgres; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON DATABASE postgres IS 'default administrative connection database';


--
-- PostgreSQL database dump complete
--

\unrestrict 3Hf9dKU8GMIebah7htF4FuZAzYthKmnSgLeTb7UamL5BuoOszEE0T8c6mKrjkzL

--
-- PostgreSQL database cluster dump complete
--
