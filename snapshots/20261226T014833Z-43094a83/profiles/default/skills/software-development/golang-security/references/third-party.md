# Third-Party Data Leak Rules

Third-party monitoring and analytics services can inadvertently transmit sensitive user data to external systems.

**Rules:**

1. PII MUST be filtered before sending to third-party services.
2. Error tracking MUST NOT receive raw user data — use `BeforeSend` hooks to redact.

---

## Overview

These rules detect Go code that sends data to third-party services. Always review what data is being transmitted and ensure it complies with privacy regulations (GDPR, CCPA, etc.).

---

## Common Vulnerable Services

| Service          | Risk                                                  |
| ---------------- | ----------------------------------------------------- |
| Airbrake         | Error tracking - sensitive data may be sent           |
| Bugsnag          | Error tracking - sensitive data exposure              |
| Sentry           | Error tracking - sensitive data in breadcrumbs/events |
| Rollbar          | Error tracking - sensitive data leaks                 |
| Honeybadger      | Error tracking - sensitive data leaks                 |
| New Relic        | Monitoring - sensitive data exposure                  |
| Datadog          | Monitoring - sensitive data in telemetry              |
| OpenTelemetry    | Observability - sensitive data in traces/metrics      |
| Google Analytics | Analytics - PII tracking risks                        |
| Algolia          | Search API - data exfiltration risks                  |
| Segment          | Analytics - PII tracking risks                        |
| BigQuery         | Analytics - sensitive data in queries                 |
| ClickHouse       | Database - sensitive data queries                     |
| Elasticsearch    | Search engine - sensitive data in queries             |

---

## Error Tracking Services — Medium

**Review before use:**

```go
import "github.com/getsentry/sentry-go"

// Review first: error strings, breadcrumbs, and any request on the hub's scope
// (e.g. set by sentryhttp) are sent.
sentry.CaptureException(err)
```

**Good:**

```go
// Denylists on names miss things: drop request data and breadcrumbs wholesale,
// then re-add only reviewed fields.
func scrubEvent(event *sentry.Event, _ *sentry.EventHint) *sentry.Event {
    if r := event.Request; r != nil {
        // r.URL keeps the path: clear it too if paths carry tokens or IDs.
        r.Headers, r.Cookies, r.QueryString, r.Data, r.Env = nil, "", "", "", nil
    }
    event.Breadcrumbs = nil
    return event
}

func initSentry() error {
    return sentry.Init(sentry.ClientOptions{
        Dsn:                   "https://xxx@sentry.io/123",
        BeforeSend:            scrubEvent,
        BeforeSendTransaction: scrubEvent, // BeforeSend is not called for transactions
    })
}
```

Fail startup if `initSentry` returns an error. Also review what the hook above does not touch: exception values and `Message` (error strings), `Contexts`, `Tags`, `User`, transaction span data, and `ClientOptions.DataCollection` (what the SDK collects in the first place).

---

## Analytics/Monitoring Services — Medium

**Bad:**

```go
analytics.Track("user_signed_up", analytics.Properties{
    "email":   user.Email,   // DON'T: PII!
    "phone":   user.Phone,   // DON'T: PII!
    "address": user.Address, // DON'T: PII!
})
```

**Good:**

```go
analytics.Track("user_signed_up", analytics.Properties{
    "user_id":        user.ID,          // OK: Internal identifier
    "plan":           user.Plan,        // OK: Business data
    "country":        user.CountryCode, // OK: Non-identifying
})

// Hash PII for correlation
// Use HMAC-SHA256 with a server-side secret key (not a bare/truncated hash,
// which is trivially reversible for guessable inputs like emails).
func hashEmail(key []byte, email string) string {
    h := hmac.New(sha256.New, key)
    h.Write([]byte(email))
    return hex.EncodeToString(h.Sum(nil)) // keep the full digest
}
```

---

## Data Filtering Layer

An allowlist of the fields you send is safer than a denylist. If you must filter by name, walk nested values too. This sketch descends only into `map[string]any` and `[]any` (decoded JSON); structs and typed maps or slices pass through unredacted.

```go
type DataFilter struct {
    sensitiveFields []string
}

func NewDataFilter() *DataFilter {
    return &DataFilter{
        sensitiveFields: []string{
            "password", "passwd", "pwd", "token", "secret", "key", "credential",
            "authorization", "cookie", "session", "email",
            "phone", "address", "ssn", "credit_card", "bank_account",
        },
    }
}

func (f *DataFilter) Filter(data map[string]any) map[string]any {
    result := make(map[string]any, len(data))
    for k, v := range data {
        if f.isSensitive(k) {
            result[k] = "[REDACTED]"
        } else {
            result[k] = f.filterValue(v)
        }
    }
    return result
}

func (f *DataFilter) isSensitive(key string) bool {
    key = strings.ToLower(key)
    return slices.ContainsFunc(f.sensitiveFields, func(field string) bool {
        return strings.Contains(key, field)
    })
}

func (f *DataFilter) filterValue(v any) any {
    switch x := v.(type) {
    case map[string]any:
        return f.Filter(x)
    case []any:
        out := make([]any, len(x))
        for i, e := range x {
            out[i] = f.filterValue(e)
        }
        return out
    }
    return v
}
```

---

## Review Checklist

Before integrating any third-party service:

- [ ] Identify what data is being sent
- [ ] Remove any PII/PHI from transmitted data
- [ ] Review data residency requirements
- [ ] Implement data retention policies
- [ ] Set up data export logging/auditing
- [ ] Configure error handling to avoid data exposure
- [ ] Review terms of service for data usage
- [ ] Implement user consent management
- [ ] Support data deletion requests
- [ ] Conduct regular data flow audits

---

## CWE References

- **CWE-200**: Exposure of Sensitive Information
- **CWE-359**: Exposure of Private Personal Information
- **CWE-201**: Information Exposure Through Sent Data
