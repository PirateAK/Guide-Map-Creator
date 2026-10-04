# Auth Testing Playbook (Guide Map Creator)

Dual auth: email/password (JWT cookies: access_token 60min, refresh_token 7d) + Emergent Google
sign-in (session_token cookie backed by `user_sessions` collection). get_current_user accepts
cookies OR `Authorization: Bearer <token>` where token is either a JWT access token or a session_token.

## Step 1: Email/password API test
```
curl -c /tmp/cookies.txt -X POST http://localhost:8001/api/auth/login -H "Content-Type: application/json" \
  -d '{"email":"creator@guidemapcreator.com","password":"creator123"}'
curl -b /tmp/cookies.txt http://localhost:8001/api/auth/me
```
Login returns the user object and sets access_token + refresh_token cookies; /me returns the same user.

## Step 2: Fabricate a Google-style session (no real OAuth in tests)
```
mongosh --eval "
use('test_database');
var userId = 'user_test' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({_id: userId, email: 'test.google.' + Date.now() + '@example.com', name: 'Test Google User', picture: '', created_at: new Date().toISOString()});
db.user_sessions.insertOne({_id: 'sess'+Date.now(), user_id: userId, session_token: sessionToken, expires_at: new Date(Date.now() + 7*24*60*60*1000).toISOString(), created_at: new Date().toISOString()});
print('Session token: ' + sessionToken);
"
curl http://localhost:8001/api/auth/me -H "Authorization: Bearer <sessionToken>"
```
NOTE: users use `_id` as the custom string id (user_<hex12>), never ObjectId.

## Step 3: Protected publish flow
```
curl -b /tmp/cookies.txt -X POST http://localhost:8001/api/books/<bid>/publish -H "Content-Type: application/json" -d '{"description":"test"}'
curl http://localhost:8001/api/guides/<token>        # public, increments views
curl -o /tmp/g.pdf http://localhost:8001/api/guides/<token>/pdf
```
Unauthed publish must 401.

## Step 4: Browser testing
- Sign in via header "Sign in" button (data-testid signin-btn) → auth-dialog → auth-email-input /
  auth-password-input / auth-submit-btn. Account menu: account-menu-btn, my-guides-menu-item, signout-menu-item.
- Publish: Guide Book tab → open a book → publish-online-btn → publish-dialog → publish-desc-input → publish-submit-btn → publish-link.
- Public page route: /guide/{token} (guide-title, guide-download-btn).
- Google button redirects to auth.emergentagent.com — do NOT follow in automated tests; test the
  #session_id= callback only by cookie fabrication (Step 2) if needed.

## Cleanup
```
mongosh --eval "use('test_database'); db.users.deleteMany({email:/test\.google\./}); db.user_sessions.deleteMany({session_token:/test_session/});"
```
