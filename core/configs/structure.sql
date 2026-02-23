--
-- PostgreSQL database cluster dump
--

\restrict nWIeoQs4bcUInNnrdV2vgOJ72nJVG8R1zacjKcduZmZWvighrdzjYEVUgHrfrcQ

SET default_transaction_read_only = off;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

--
-- Roles
--

CREATE ROLE jdb_user;
ALTER ROLE jdb_user WITH SUPERUSER INHERIT CREATEROLE CREATEDB LOGIN REPLICATION BYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:OubJyt9K30FPLmrCEuwrWg==$DjXlMDrS7ulO8pW/tVkO0YEKAb+3soSGnqI+G5PVOss=:lk6b8ODChyLFbvrv+KK7kYH5ILUhy7oCJE22Kswh0a0=';

--
-- User Configurations
--








\unrestrict nWIeoQs4bcUInNnrdV2vgOJ72nJVG8R1zacjKcduZmZWvighrdzjYEVUgHrfrcQ

--
-- Databases
--

--
-- Database "template1" dump
--

\connect template1

--
-- PostgreSQL database dump
--

\restrict Iw6JJrquqDF9K89pCs9mFA9bhhRHNmSo2fZgsf4LhJqXUy3SABxQYI2RWv8Lp6L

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
-- PostgreSQL database dump complete
--

\unrestrict Iw6JJrquqDF9K89pCs9mFA9bhhRHNmSo2fZgsf4LhJqXUy3SABxQYI2RWv8Lp6L

--
-- Database "jooya_db" dump
--

--
-- PostgreSQL database dump
--

\restrict KcdY9HV4Dgvgp9K0VEd1IaxgqwgFcfW8Y5AofV6nos2fHKAxCFdgpeQ7lo4j9nq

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
-- Name: jooya_db; Type: DATABASE; Schema: -; Owner: jdb_user
--

CREATE DATABASE jooya_db WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.utf8';


ALTER DATABASE jooya_db OWNER TO jdb_user;

\unrestrict KcdY9HV4Dgvgp9K0VEd1IaxgqwgFcfW8Y5AofV6nos2fHKAxCFdgpeQ7lo4j9nq
\connect jooya_db
\restrict KcdY9HV4Dgvgp9K0VEd1IaxgqwgFcfW8Y5AofV6nos2fHKAxCFdgpeQ7lo4j9nq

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
-- Name: errorcategory; Type: TYPE; Schema: public; Owner: jdb_user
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


ALTER TYPE public.errorcategory OWNER TO jdb_user;

--
-- Name: frontierstatus; Type: TYPE; Schema: public; Owner: jdb_user
--

CREATE TYPE public.frontierstatus AS ENUM (
    'PENDING',
    'SCHEDULED',
    'IN_PROGRESS',
    'DONE',
    'FAILED',
    'SKIPPED_ROBOTS'
);


ALTER TYPE public.frontierstatus OWNER TO jdb_user;

--
-- Name: sourcekind; Type: TYPE; Schema: public; Owner: jdb_user
--

CREATE TYPE public.sourcekind AS ENUM (
    'WEBSITE',
    'RSS',
    'API'
);


ALTER TYPE public.sourcekind OWNER TO jdb_user;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: crawl_error_logs; Type: TABLE; Schema: public; Owner: jdb_user
--

CREATE TABLE public.crawl_error_logs (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    status_code integer,
    error_message text,
    "timestamp" timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    worker_id integer
);


ALTER TABLE public.crawl_error_logs OWNER TO jdb_user;

--
-- Name: TABLE crawl_error_logs; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.crawl_error_logs IS 'لاگ خطاهای خزش.';


--
-- Name: crawl_error_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.crawl_error_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.crawl_error_logs_id_seq OWNER TO jdb_user;

--
-- Name: crawl_error_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.crawl_error_logs_id_seq OWNED BY public.crawl_error_logs.id;


--
-- Name: crawl_queue; Type: TABLE; Schema: public; Owner: jdb_user
--

CREATE TABLE public.crawl_queue (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    status character varying(20) DEFAULT 'pending'::character varying NOT NULL,
    priority integer DEFAULT 0 NOT NULL,
    scheduled_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    last_attempt_at timestamp with time zone,
    error_count integer DEFAULT 0 NOT NULL
);


ALTER TABLE public.crawl_queue OWNER TO jdb_user;

--
-- Name: TABLE crawl_queue; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.crawl_queue IS 'صف URL ها برای خزش.';


--
-- Name: crawl_queue_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.crawl_queue_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.crawl_queue_id_seq OWNER TO jdb_user;

--
-- Name: crawl_queue_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.crawl_queue_id_seq OWNED BY public.crawl_queue.id;


--
-- Name: crawled_pages; Type: TABLE; Schema: public; Owner: jdb_user
--

CREATE TABLE public.crawled_pages (
    id integer NOT NULL,
    url character varying(2048) NOT NULL,
    status_code integer NOT NULL,
    title character varying(512),
    content_preview text,
    fetched_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


ALTER TABLE public.crawled_pages OWNER TO jdb_user;

--
-- Name: TABLE crawled_pages; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.crawled_pages IS 'اطلاعات پایه‌ای صفحات خزیده‌شده.';


--
-- Name: crawled_pages_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.crawled_pages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.crawled_pages_id_seq OWNER TO jdb_user;

--
-- Name: crawled_pages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.crawled_pages_id_seq OWNED BY public.crawled_pages.id;


--
-- Name: domain_crawl_policy; Type: TABLE; Schema: public; Owner: jdb_user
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


ALTER TABLE public.domain_crawl_policy OWNER TO jdb_user;

--
-- Name: TABLE domain_crawl_policy; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.domain_crawl_policy IS 'کنترل نرخ خزش هر دامنه (crawl politeness).';


--
-- Name: domain_crawl_policy_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.domain_crawl_policy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.domain_crawl_policy_id_seq OWNER TO jdb_user;

--
-- Name: domain_crawl_policy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.domain_crawl_policy_id_seq OWNED BY public.domain_crawl_policy.id;


--
-- Name: outbound_links; Type: TABLE; Schema: public; Owner: jdb_user
--

CREATE TABLE public.outbound_links (
    id integer NOT NULL,
    target_url character varying(2048) NOT NULL,
    is_internal boolean DEFAULT true NOT NULL,
    discovered_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    source_page_id integer NOT NULL
);


ALTER TABLE public.outbound_links OWNER TO jdb_user;

--
-- Name: TABLE outbound_links; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.outbound_links IS 'لینک‌های خروجی هر صفحه (برای گراف وب / PageRank و ...).';


--
-- Name: outbound_links_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.outbound_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.outbound_links_id_seq OWNER TO jdb_user;

--
-- Name: outbound_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.outbound_links_id_seq OWNED BY public.outbound_links.id;


--
-- Name: page_metadata; Type: TABLE; Schema: public; Owner: jdb_user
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


ALTER TABLE public.page_metadata OWNER TO jdb_user;

--
-- Name: TABLE page_metadata; Type: COMMENT; Schema: public; Owner: jdb_user
--

COMMENT ON TABLE public.page_metadata IS 'متادیتا و مشخصات تحلیلی صفحات.';


--
-- Name: page_metadata_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.page_metadata_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.page_metadata_id_seq OWNER TO jdb_user;

--
-- Name: page_metadata_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.page_metadata_id_seq OWNED BY public.page_metadata.id;


--
-- Name: robots_cache; Type: TABLE; Schema: public; Owner: jdb_user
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


ALTER TABLE public.robots_cache OWNER TO jdb_user;

--
-- Name: robots_cache_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.robots_cache_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.robots_cache_id_seq OWNER TO jdb_user;

--
-- Name: robots_cache_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.robots_cache_id_seq OWNED BY public.robots_cache.id;


--
-- Name: source_stats; Type: TABLE; Schema: public; Owner: jdb_user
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


ALTER TABLE public.source_stats OWNER TO jdb_user;

--
-- Name: source_stats_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.source_stats_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.source_stats_id_seq OWNER TO jdb_user;

--
-- Name: source_stats_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.source_stats_id_seq OWNED BY public.source_stats.id;


--
-- Name: sources; Type: TABLE; Schema: public; Owner: jdb_user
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


ALTER TABLE public.sources OWNER TO jdb_user;

--
-- Name: sources_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.sources_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.sources_id_seq OWNER TO jdb_user;

--
-- Name: sources_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.sources_id_seq OWNED BY public.sources.id;


--
-- Name: urls_frontier; Type: TABLE; Schema: public; Owner: jdb_user
--

CREATE TABLE public.urls_frontier (
    id integer NOT NULL,
    url text NOT NULL,
    source_id integer NOT NULL,
    depth integer DEFAULT 0,
    priority integer DEFAULT 0,
    status public.frontierstatus DEFAULT 'PENDING'::public.frontierstatus,
    scheduled_for timestamp with time zone,
    last_scheduled_at timestamp with time zone,
    fail_count integer DEFAULT 0,
    last_http_status integer,
    last_error_code character varying(50),
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    error_category public.errorcategory
);


ALTER TABLE public.urls_frontier OWNER TO jdb_user;

--
-- Name: urls_frontier_id_seq; Type: SEQUENCE; Schema: public; Owner: jdb_user
--

CREATE SEQUENCE public.urls_frontier_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.urls_frontier_id_seq OWNER TO jdb_user;

--
-- Name: urls_frontier_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: jdb_user
--

ALTER SEQUENCE public.urls_frontier_id_seq OWNED BY public.urls_frontier.id;


--
-- Name: crawl_error_logs id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawl_error_logs ALTER COLUMN id SET DEFAULT nextval('public.crawl_error_logs_id_seq'::regclass);


--
-- Name: crawl_queue id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawl_queue ALTER COLUMN id SET DEFAULT nextval('public.crawl_queue_id_seq'::regclass);


--
-- Name: crawled_pages id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawled_pages ALTER COLUMN id SET DEFAULT nextval('public.crawled_pages_id_seq'::regclass);


--
-- Name: domain_crawl_policy id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.domain_crawl_policy ALTER COLUMN id SET DEFAULT nextval('public.domain_crawl_policy_id_seq'::regclass);


--
-- Name: outbound_links id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.outbound_links ALTER COLUMN id SET DEFAULT nextval('public.outbound_links_id_seq'::regclass);


--
-- Name: page_metadata id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.page_metadata ALTER COLUMN id SET DEFAULT nextval('public.page_metadata_id_seq'::regclass);


--
-- Name: robots_cache id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.robots_cache ALTER COLUMN id SET DEFAULT nextval('public.robots_cache_id_seq'::regclass);


--
-- Name: source_stats id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.source_stats ALTER COLUMN id SET DEFAULT nextval('public.source_stats_id_seq'::regclass);


--
-- Name: sources id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.sources ALTER COLUMN id SET DEFAULT nextval('public.sources_id_seq'::regclass);


--
-- Name: urls_frontier id; Type: DEFAULT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.urls_frontier ALTER COLUMN id SET DEFAULT nextval('public.urls_frontier_id_seq'::regclass);


--
-- Name: crawl_error_logs crawl_error_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawl_error_logs
    ADD CONSTRAINT crawl_error_logs_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue crawl_queue_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawl_queue
    ADD CONSTRAINT crawl_queue_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue crawl_queue_url_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawl_queue
    ADD CONSTRAINT crawl_queue_url_key UNIQUE (url);


--
-- Name: crawled_pages crawled_pages_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawled_pages
    ADD CONSTRAINT crawled_pages_pkey PRIMARY KEY (id);


--
-- Name: crawled_pages crawled_pages_url_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.crawled_pages
    ADD CONSTRAINT crawled_pages_url_key UNIQUE (url);


--
-- Name: domain_crawl_policy domain_crawl_policy_domain_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.domain_crawl_policy
    ADD CONSTRAINT domain_crawl_policy_domain_key UNIQUE (domain);


--
-- Name: domain_crawl_policy domain_crawl_policy_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.domain_crawl_policy
    ADD CONSTRAINT domain_crawl_policy_pkey PRIMARY KEY (id);


--
-- Name: outbound_links outbound_links_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_pkey PRIMARY KEY (id);


--
-- Name: outbound_links outbound_links_unique_edge; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_unique_edge UNIQUE (source_page_id, target_url);


--
-- Name: page_metadata page_metadata_page_id_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_page_id_key UNIQUE (page_id);


--
-- Name: page_metadata page_metadata_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_pkey PRIMARY KEY (id);


--
-- Name: robots_cache robots_cache_host_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.robots_cache
    ADD CONSTRAINT robots_cache_host_key UNIQUE (host);


--
-- Name: robots_cache robots_cache_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.robots_cache
    ADD CONSTRAINT robots_cache_pkey PRIMARY KEY (id);


--
-- Name: source_stats source_stats_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_pkey PRIMARY KEY (id);


--
-- Name: source_stats source_stats_source_id_key; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_source_id_key UNIQUE (source_id);


--
-- Name: sources sources_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.sources
    ADD CONSTRAINT sources_pkey PRIMARY KEY (id);


--
-- Name: urls_frontier uq_frontier_url_source; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT uq_frontier_url_source UNIQUE (url, source_id);


--
-- Name: urls_frontier urls_frontier_pkey; Type: CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT urls_frontier_pkey PRIMARY KEY (id);


--
-- Name: crawl_queue_scheduled_at_idx; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX crawl_queue_scheduled_at_idx ON public.crawl_queue USING btree (scheduled_at);


--
-- Name: idx_crawl_error_url_2f377e; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawl_error_url_2f377e ON public.crawl_error_logs USING btree (url);


--
-- Name: idx_crawl_error_url_31789c; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawl_error_url_31789c ON public.crawl_error_logs USING btree (url, "timestamp");


--
-- Name: idx_crawl_queue_priorit_2868b4; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawl_queue_priorit_2868b4 ON public.crawl_queue USING btree (priority);


--
-- Name: idx_crawl_queue_status_1263cf; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawl_queue_status_1263cf ON public.crawl_queue USING btree (status);


--
-- Name: idx_crawl_queue_status_cefda8; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawl_queue_status_cefda8 ON public.crawl_queue USING btree (status, priority);


--
-- Name: idx_crawled_pag_url_1fdf8c; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawled_pag_url_1fdf8c ON public.crawled_pages USING btree (url);


--
-- Name: idx_crawled_pag_url_953884; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_crawled_pag_url_953884 ON public.crawled_pages USING btree (url, fetched_at);


--
-- Name: idx_domain_craw_domain_d0346d; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_domain_craw_domain_d0346d ON public.domain_crawl_policy USING btree (domain);


--
-- Name: idx_frontier_dequeue; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_frontier_dequeue ON public.urls_frontier USING btree (status, scheduled_for, priority DESC, id);


--
-- Name: idx_frontier_source_status; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_frontier_source_status ON public.urls_frontier USING btree (source_id, status);


--
-- Name: idx_outbound_li_target__1170f8; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_outbound_li_target__1170f8 ON public.outbound_links USING btree (target_url);


--
-- Name: idx_page_metada_canonic_c4005e; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_canonic_c4005e ON public.page_metadata USING btree (canonical_url);


--
-- Name: idx_page_metada_content_aff1c3; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_content_aff1c3 ON public.page_metadata USING btree (content_quality);


--
-- Name: idx_page_metada_extract_e30ffc; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_extract_e30ffc ON public.page_metadata USING btree (extractor_version);


--
-- Name: idx_page_metada_hash_ht_3dd935; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_hash_ht_3dd935 ON public.page_metadata USING btree (hash_html);


--
-- Name: idx_page_metada_hash_te_23f560; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_hash_te_23f560 ON public.page_metadata USING btree (hash_text);


--
-- Name: idx_page_metada_hash_te_f03086; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_hash_te_f03086 ON public.page_metadata USING btree (hash_text, hash_html);


--
-- Name: idx_page_metada_is_feed_3f962e; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_is_feed_3f962e ON public.page_metadata USING btree (is_feed_or_category);


--
-- Name: idx_page_metada_is_feed_b20d83; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_is_feed_b20d83 ON public.page_metadata USING btree (is_feed);


--
-- Name: idx_page_metada_languag_d50462; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_languag_d50462 ON public.page_metadata USING btree (language);


--
-- Name: idx_page_metada_skip_in_8c8b88; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metada_skip_in_8c8b88 ON public.page_metadata USING btree (skip_indexing);


--
-- Name: idx_page_metadata_content_quality; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metadata_content_quality ON public.page_metadata USING btree (content_quality);


--
-- Name: idx_page_metadata_is_feed; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metadata_is_feed ON public.page_metadata USING btree (is_feed);


--
-- Name: idx_page_metadata_language; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metadata_language ON public.page_metadata USING btree (language);


--
-- Name: idx_page_metadata_skip_indexing; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX idx_page_metadata_skip_indexing ON public.page_metadata USING btree (skip_indexing);


--
-- Name: page_metadata_canonical_url_idx; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX page_metadata_canonical_url_idx ON public.page_metadata USING btree (canonical_url);


--
-- Name: page_metadata_hash_html_idx; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX page_metadata_hash_html_idx ON public.page_metadata USING btree (hash_html);


--
-- Name: page_metadata_hash_text_idx; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX page_metadata_hash_text_idx ON public.page_metadata USING btree (hash_text);


--
-- Name: page_metadata_skip_indexing_idx; Type: INDEX; Schema: public; Owner: jdb_user
--

CREATE INDEX page_metadata_skip_indexing_idx ON public.page_metadata USING btree (skip_indexing);


--
-- Name: outbound_links outbound_links_source_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.outbound_links
    ADD CONSTRAINT outbound_links_source_page_id_fkey FOREIGN KEY (source_page_id) REFERENCES public.crawled_pages(id) ON DELETE CASCADE;


--
-- Name: page_metadata page_metadata_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.page_metadata
    ADD CONSTRAINT page_metadata_page_id_fkey FOREIGN KEY (page_id) REFERENCES public.crawled_pages(id) ON DELETE CASCADE;


--
-- Name: source_stats source_stats_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.source_stats
    ADD CONSTRAINT source_stats_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.sources(id);


--
-- Name: urls_frontier urls_frontier_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: jdb_user
--

ALTER TABLE ONLY public.urls_frontier
    ADD CONSTRAINT urls_frontier_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.sources(id);


--
-- PostgreSQL database dump complete
--

\unrestrict KcdY9HV4Dgvgp9K0VEd1IaxgqwgFcfW8Y5AofV6nos2fHKAxCFdgpeQ7lo4j9nq

--
-- Database "postgres" dump
--

\connect postgres

--
-- PostgreSQL database dump
--

\restrict No1FgrLon7CR6r5sRbR59YAjPq4xdr7aMBOovatDtdyoZTl3GoTo3zMa0pX7c7z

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
-- PostgreSQL database dump complete
--

\unrestrict No1FgrLon7CR6r5sRbR59YAjPq4xdr7aMBOovatDtdyoZTl3GoTo3zMa0pX7c7z

--
-- PostgreSQL database cluster dump complete
--

