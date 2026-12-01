import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/api/api_client.dart';
import 'package:prepzy_app/api/api_exception.dart';
import 'package:prepzy_app/api/secure_kv.dart';
import 'package:prepzy_app/api/token_store.dart';

import 'support/fake_server.dart';

void main() {
  group('requests', () {
    test('the base URL comes from configuration and the bearer token is sent', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => jsonResponse(200, meJson()),
      });
      final h = Harness(server, stored: signedInStore());
      await h.repo.me();
      final call = server.calls.single;
      expect(call.url.toString(), '$testApiBase/v1/me');
      expect(call.headers['Authorization'], 'Bearer access-1');
    });

    test('public calls send no token', () async {
      final server = FakeServer({
        'GET /v1/platform': (r) => jsonResponse(200, platformJson()),
      });
      final h = Harness(server, stored: signedInStore());
      await h.repo.platform();
      expect(server.calls.single.headers.containsKey('Authorization'), isFalse);
    });

    test('a trailing slash on the base URL is tolerated', () async {
      final server = FakeServer({
        'GET /v1/platform': (r) => jsonResponse(200, platformJson()),
      });
      final api = ApiClient(
        baseUrl: '$testApiBase//',
        httpClient: server.client,
        tokens: TokenStore(MemoryKv()),
      );
      await api.get('/v1/platform', auth: false);
      expect(server.calls.single.url.toString(), '$testApiBase/v1/platform');
    });
  });

  group('error envelope {detail, code}', () {
    test('quota_exceeded becomes a plain message that points to the website, with no purchase flow', () async {
      final server = FakeServer({
        'POST /v1/practice/sessions': (r) => jsonResponse(402, {
              'detail': 'daily practice limit reached on the free plan',
              'code': 'quota_exceeded',
              'reset_at': '2026-11-20T00:00:00+00:00',
            }),
      });
      final h = Harness(server, stored: signedInStore());
      try {
        await h.repo.startPractice('sat_math');
        fail('should have thrown');
      } on ApiException catch (e) {
        expect(e.status, 402);
        expect(e.code, 'quota_exceeded');
        expect(e.needsPass, isTrue);
        expect(e.resetAt, '2026-11-20T00:00:00+00:00');
        expect(e.message, contains('website'));
      }
    });

    test('a missing code falls back from the status', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => jsonResponse(404, {'detail': 'x'}),
      });
      final h = Harness(server, stored: signedInStore());
      await expectLater(
        h.repo.me(),
        throwsA(isA<ApiException>().having((e) => e.code, 'code', 'not_found')),
      );
    });
  });

  group('401 -> refresh -> sign-in', () {
    test('an expired access token is refreshed once and the call repeated', () async {
      var meCalls = 0;
      final server = FakeServer({
        'GET /v1/me': (r) {
          meCalls++;
          if (r.headers['Authorization'] == 'Bearer access-1') {
            return jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'});
          }
          return jsonResponse(200, meJson());
        },
        'POST /v1/auth/refresh': (r) => jsonResponse(200, {
              'token': 'access-2',
              'refresh_token': 'refresh-2',
              'expires_in': 900,
            }),
      });
      final h = Harness(server, stored: signedInStore());
      final me = await h.repo.me();
      expect(me.email, 'asha@example.test');
      expect(meCalls, 2);
      expect(server.callsTo('POST', '/v1/auth/refresh').single.json['refresh_token'], 'refresh-1');
      expect(h.tokens.access, 'access-2');
      expect(h.tokens.refresh, 'refresh-2');
      expect(h.kv.data['auth.refresh'], 'refresh-2');
    });

    test('when the refresh fails the session ends and the app is told', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'}),
        'POST /v1/auth/refresh': (r) =>
            jsonResponse(401, {'detail': 'invalid refresh token', 'code': 'session_expired'}),
      });
      final h = Harness(server, stored: signedInStore());
      var ended = 0;
      h.api.onSessionEnded = () => ended++;
      await expectLater(
        h.repo.me(),
        throwsA(isA<ApiException>().having((e) => e.isAuth, 'isAuth', isTrue)),
      );
      expect(ended, 1);
      expect(h.tokens.hasSession, isFalse);
      expect(h.kv.data.containsKey('auth.access'), isFalse);
    });

    test('a wrong password on sign-in is shown, not treated as an expired session', () async {
      final server = FakeServer({
        'POST /v1/auth/signin': (r) => jsonResponse(
            401, {'detail': 'email or password is wrong', 'code': 'bad_credentials'}),
      });
      final h = Harness(server);
      var ended = 0;
      h.api.onSessionEnded = () => ended++;
      await expectLater(
        h.repo.signIn('a@b.co', 'nope'),
        throwsA(isA<ApiException>().having((e) => e.code, 'code', 'bad_credentials')),
      );
      expect(ended, 0);
    });
  });

  group('403 legal_reaccept_required', () {
    test('the app is told which documents to accept', () async {
      final server = FakeServer({
        'GET /v1/practice/sessions/active': (r) => jsonResponse(403, {
              'detail': 'Please read and accept the updated Terms and Privacy Notice to continue.',
              'code': 'legal_reaccept_required',
              'required': ['terms', 'privacy'],
            }),
      });
      final h = Harness(server, stored: signedInStore());
      List<String>? required;
      h.api.onLegalRequired = (r) => required = r;
      await expectLater(
        h.repo.activeSessions(),
        throwsA(isA<ApiException>().having((e) => e.isLegalReaccept, 'legal', isTrue)),
      );
      expect(required, ['terms', 'privacy']);
      // The session is NOT ended by this.
      expect(h.tokens.hasSession, isTrue);
    });
  });

  group('Retry-After and idempotency', () {
    test('429 on a GET waits for Retry-After and tries again', () async {
      var n = 0;
      final server = FakeServer({
        'GET /v1/me': (r) {
          n++;
          if (n == 1) {
            return jsonResponse(429, {'detail': 'slow down', 'code': 'rate_limited', 'retry_after': 2},
                headers: {'retry-after': '2'});
          }
          return jsonResponse(200, meJson());
        },
      });
      final sleeps = <Duration>[];
      final h = Harness(server, stored: signedInStore(), sleeps: sleeps);
      await h.repo.me();
      expect(n, 2);
      expect(sleeps, [const Duration(seconds: 2)]);
    });

    test('a very long Retry-After is not waited out: the student is told instead', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => jsonResponse(429, {'detail': 'x', 'code': 'rate_limited', 'retry_after': 600}),
      });
      final sleeps = <Duration>[];
      final h = Harness(server, stored: signedInStore(), sleeps: sleeps);
      await expectLater(h.repo.me(), throwsA(isA<ApiException>()));
      expect(sleeps, isEmpty);
      expect(server.calls.length, 1);
    });

    test('a POST that is not marked repeatable is never retried', () async {
      final server = FakeServer({
        'POST /v1/practice/sessions': (r) =>
            jsonResponse(429, {'detail': 'x', 'code': 'rate_limited', 'retry_after': 1}),
      });
      final h = Harness(server, stored: signedInStore());
      await expectLater(h.repo.startPractice('sat_math'), throwsA(isA<ApiException>()));
      expect(server.calls.length, 1);
    });

    test('an answer is repeatable and a replay is read as the first result', () async {
      var n = 0;
      final server = FakeServer({
        'POST /v1/practice/sessions/s1/answer': (r) {
          n++;
          if (n == 1) {
            return jsonResponse(503, {'detail': 'busy', 'code': 'service_unavailable'},
                headers: {'retry-after': '1'});
          }
          return jsonResponse(200, {
            'correct': false,
            'correct_answer': 'B (5)',
            'response': 'C',
            'replayed': true,
            'progress': {'finished': false},
          });
        },
      });
      final h = Harness(server, stored: signedInStore());
      final result = await h.repo.answer('s1', 'sat-alg-001', 'C', seconds: 12);
      expect(result.correct, isFalse);
      expect(result.replayed, isTrue);
      expect(server.calls.length, 2);
      expect(server.calls.last.json['item_id'], 'sat-alg-001');
      expect(server.calls.last.json['response'], 'C');
    });

    test('offline is reported as offline', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => throw const SocketException('no route to host'),
      });
      final h = Harness(server, stored: signedInStore());
      await expectLater(
        h.repo.me(),
        throwsA(isA<ApiException>().having((e) => e.isOffline, 'offline', isTrue)),
      );
    });
  });

  group('sign-up and check calls', () {
    test('sign-up sends accept_terms and research_consent as given', () async {
      final server = FakeServer({
        'POST /v1/auth/signup': (r) => jsonResponse(200, {
              'student_id': 's_new',
              'token': 't',
              'refresh_token': 'r',
              'expires_in': 900,
              'consent_required': false,
            }),
      });
      final h = Harness(server);
      final outcome = await h.repo.signUp(
        name: 'Asha',
        email: ' asha@example.test ',
        password: 'longenough',
        birthYear: 2000,
        country: 'in',
        acceptTerms: true,
        researchConsent: false,
      );
      expect(outcome.session!.studentId, 's_new');
      final body = server.calls.single.json;
      expect(body['accept_terms'], isTrue);
      expect(body['research_consent'], isFalse);
      expect(body['email'], 'asha@example.test');
      expect(body['country'], 'IN');
      expect(body.containsKey('guardian_email'), isFalse);
      expect(server.calls.single.headers.containsKey('Authorization'), isFalse);
    });

    test('a 202 check_email reply is not a session', () async {
      final server = FakeServer({
        'POST /v1/auth/signup': (r) => jsonResponse(202, {
              'status': 'check_email',
              'message': 'Check your inbox.',
            }),
      });
      final h = Harness(server);
      final outcome = await h.repo.signUp(
        name: 'A',
        email: 'a@b.co',
        password: 'longenough',
        birthYear: 2000,
        country: '',
        acceptTerms: true,
        researchConsent: false,
      );
      expect(outcome.session, isNull);
      expect(outcome.checkEmailMessage, 'Check your inbox.');
    });

    test('a check carries its attempt key and the typed working only', () async {
      final server = FakeServer({
        'POST /v1/check': (r) => jsonResponse(200, {
              'verdict': 'needs_review',
              'headline': 'x',
              'lines': <dynamic>[],
              'answer_status': 'no_key',
              'question': {'question': 'q'},
            }),
      });
      final h = Harness(server, stored: signedInStore());
      final result = await h.repo.check(
        cartridge: 'sat_math',
        questionId: 'sat-alg-001',
        working: '3x + 5 = 20\n3x = 15\nAnswer: B',
        attemptKey: 'chk1234567890abcdef',
      );
      expect(result.abstained, isTrue);
      final body = server.calls.single.json;
      expect(body['attempt_key'], 'chk1234567890abcdef');
      expect(body['cartridge'], 'sat_math');
      expect(body.keys.toSet(), {'cartridge', 'question_id', 'working', 'attempt_key'});
    });
  });
}
