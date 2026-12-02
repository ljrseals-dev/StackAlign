/*
 * Copyright (c) 2026 Lewis James Seals Jr.
 * SPDX-License-Identifier: MIT
 * Author: Lewis James Seals Jr.
 * Repository: https://github.com/ljrseals-dev/StackAlign
 *
 * Adapted from ljrseals-dev/StackAlign-FCIM. Observation-only HTTP/2 telemetry.
 * Request-path allocation failure is fail-open: telemetry must not fail a request.
 */
#include <ngx_config.h>
#include <ngx_core.h>
#include <ngx_http.h>

#if (NGX_HTTP_V2) && defined(FCIM_WITH_STREAM_ID)
#include <ngx_http_v2.h>
#define FCIM_SID(r)  ((r)->stream ? (ngx_uint_t) (r)->stream->id : 0)
#else
#define FCIM_SID(r)  ((ngx_uint_t) 0)
#endif

typedef struct { ngx_msec_t start; } ngx_http_fcim_ctx_t;
typedef struct { ngx_flag_t enabled; ngx_msec_t warn_duration; } ngx_http_fcim_srv_conf_t;

static ngx_int_t ngx_http_fcim_postconf(ngx_conf_t *cf);
static ngx_int_t ngx_http_fcim_preaccess(ngx_http_request_t *r);
static ngx_int_t ngx_http_fcim_log(ngx_http_request_t *r);
static void *ngx_http_fcim_create_srv_conf(ngx_conf_t *cf);
static char *ngx_http_fcim_merge_srv_conf(ngx_conf_t *cf, void *parent, void *child);

static ngx_command_t ngx_http_fcim_log_commands[] = {
    { ngx_string("fcim_log"),
      NGX_HTTP_MAIN_CONF|NGX_HTTP_SRV_CONF|NGX_CONF_FLAG,
      ngx_conf_set_flag_slot, NGX_HTTP_SRV_CONF_OFFSET,
      offsetof(ngx_http_fcim_srv_conf_t, enabled), NULL },
    { ngx_string("fcim_log_warn_duration"),
      NGX_HTTP_MAIN_CONF|NGX_HTTP_SRV_CONF|NGX_CONF_TAKE1,
      ngx_conf_set_msec_slot, NGX_HTTP_SRV_CONF_OFFSET,
      offsetof(ngx_http_fcim_srv_conf_t, warn_duration), NULL },
    ngx_null_command
};

static ngx_http_module_t ngx_http_fcim_log_module_ctx = {
    NULL, ngx_http_fcim_postconf, NULL, NULL,
    ngx_http_fcim_create_srv_conf, ngx_http_fcim_merge_srv_conf, NULL, NULL
};

ngx_module_t ngx_http_fcim_log_module = {
    NGX_MODULE_V1, &ngx_http_fcim_log_module_ctx, ngx_http_fcim_log_commands,
    NGX_HTTP_MODULE, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
    NGX_MODULE_V1_PADDING
};

static void *
ngx_http_fcim_create_srv_conf(ngx_conf_t *cf)
{
    ngx_http_fcim_srv_conf_t *conf = ngx_pcalloc(cf->pool, sizeof(*conf));
    if (conf == NULL) return NULL;
    conf->enabled = NGX_CONF_UNSET;
    conf->warn_duration = NGX_CONF_UNSET_MSEC;
    return conf;
}

static char *
ngx_http_fcim_merge_srv_conf(ngx_conf_t *cf, void *parent, void *child)
{
    ngx_http_fcim_srv_conf_t *prev = parent;
    ngx_http_fcim_srv_conf_t *conf = child;
    ngx_conf_merge_value(conf->enabled, prev->enabled, 0);
    ngx_conf_merge_msec_value(conf->warn_duration, prev->warn_duration, 30000);
    return NGX_CONF_OK;
}

static ngx_int_t
ngx_http_fcim_postconf(ngx_conf_t *cf)
{
    ngx_http_core_main_conf_t *cmcf =
        ngx_http_conf_get_module_main_conf(cf, ngx_http_core_module);
    ngx_http_handler_pt *h;

    h = ngx_array_push(&cmcf->phases[NGX_HTTP_PREACCESS_PHASE].handlers);
    if (h == NULL) return NGX_ERROR;
    *h = ngx_http_fcim_preaccess;

    h = ngx_array_push(&cmcf->phases[NGX_HTTP_LOG_PHASE].handlers);
    if (h == NULL) return NGX_ERROR;
    *h = ngx_http_fcim_log;
    return NGX_OK;
}

static ngx_int_t
ngx_http_fcim_preaccess(ngx_http_request_t *r)
{
    ngx_http_fcim_srv_conf_t *fscf =
        ngx_http_get_module_srv_conf(r, ngx_http_fcim_log_module);
    ngx_http_fcim_ctx_t *ctx;

    if (!fscf->enabled ||
        ngx_http_get_module_ctx(r, ngx_http_fcim_log_module) != NULL)
        return NGX_DECLINED;

    ctx = ngx_pcalloc(r->pool, sizeof(*ctx));
    if (ctx == NULL) {
        /* Fail open: telemetry allocation failure must not become an HTTP error. */
        ngx_log_error(NGX_LOG_ERR, r->connection->log, 0,
                      "fcim: telemetry context allocation failed; request continues");
        return NGX_DECLINED;
    }

    ctx->start = ngx_current_msec;
    ngx_http_set_ctx(r, ctx, ngx_http_fcim_log_module);
    return NGX_DECLINED;
}

static ngx_int_t
ngx_http_fcim_log(ngx_http_request_t *r)
{
    ngx_http_fcim_srv_conf_t *fscf =
        ngx_http_get_module_srv_conf(r, ngx_http_fcim_log_module);
    ngx_http_fcim_ctx_t *ctx =
        ngx_http_get_module_ctx(r, ngx_http_fcim_log_module);
    ngx_msec_t dur;

    if (!fscf->enabled || ctx == NULL) return NGX_DECLINED;
    dur = ngx_current_msec - ctx->start;

    /* conn_sent is per CONNECTION (HTTP/2 multiplexes); req_in is this request. */
    ngx_log_error(NGX_LOG_INFO, r->connection->log, 0,
                  "fcim: conn=%uA h=%ui sid=%ui dur=%Mms conn_sent=%O req_in=%O",
                  r->connection->number, (ngx_uint_t) r->http_version,
                  FCIM_SID(r), dur, r->connection->sent, r->request_length);

    if (fscf->warn_duration && dur > fscf->warn_duration) {
        ngx_log_error(NGX_LOG_WARN, r->connection->log, 0,
                      "fcim: LONG_REQUEST conn=%uA sid=%ui dur=%Mms",
                      r->connection->number, FCIM_SID(r), dur);
    }
    return NGX_DECLINED;
}
