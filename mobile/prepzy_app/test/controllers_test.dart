import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/api/api_exception.dart';
import 'package:prepzy_app/state/check_controller.dart';
import 'package:prepzy_app/state/practice_controller.dart';

import 'support/fake_server.dart';

Map<String, dynamic> _question({String id = 'sat-alg-001', bool choices = true}) => {
      'id': id,
      'question': 'What is the positive solution to x^2 - 5x - 14 = 0?',
      'choices': choices
          ? {'A': '2', 'B': '5', 'C': '7', 'D': '14'}
          : <String, dynamic>{},
      'answer_format': choices ? 'multiple_choice' : 'student_produced_response',
      'multi': false,
      'position': 1,
      'total': 10,
    };

void main() {
  group('PracticeController', () {
    test('start creates a session, shows the question, and displays the server\'s verdict', () async {
      final server = FakeServer({
        'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {'sessions': <dynamic>[]}),
        'POST /v1/practice/sessions': (r) => jsonResponse(200, {
              'session_id': 'sess1',
              'cartridge': 'sat_math',
              'mode': 'adaptive',
              'length': 10,
              'answered': 0,
              'finished': false,
            }),
        'GET /v1/practice/sessions/sess1/next': (r) =>
            jsonResponse(200, {'done': false, 'item': _question(), 'mode': 'adaptive'}),
        'POST /v1/practice/sessions/sess1/answer': (r) => jsonResponse(200, {
              // The server says the answer is wrong. The app must show exactly that.
              'correct': false,
              'correct_answer': 'C (7)',
              'response': 'B',
              'why': 'You solved for the negative root.',
              'solution': ['(x - 7)(x + 2) = 0', 'x = 7'],
              'progress': {'answered': 1, 'length': 10, 'finished': false},
              'learning': {
                'mistake_id': 'm1',
                'name': 'Sign slip',
                'next_step': {'label': 'Solve 2 fresh questions on your own'},
              },
            }),
      });
      final h = Harness(server, stored: signedInStore());
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');

      await c.start('sat_math');
      expect(c.stage, PracticeStage.question);
      expect(c.question!.choices.keys.toList(), ['A', 'B', 'C', 'D']);
      expect(c.canSubmit, isFalse);

      c.toggleChoice('B');
      expect(c.canSubmit, isTrue);
      await c.submit();

      expect(c.stage, PracticeStage.answered);
      expect(c.result!.correct, isFalse);
      expect(c.result!.correctAnswer, 'C (7)');
      expect(c.result!.learning!.name, 'Sign slip');
      final sent = server.callsTo('POST', '/v1/practice/sessions/sess1/answer').single.json;
      expect(sent['item_id'], 'sat-alg-001');
      expect(sent['response'], 'B');
      // The request carries only the answer, never a verdict.
      expect(sent.containsKey('correct'), isFalse);
    });

    test('an unfinished set for the same exam is resumed instead of started again', () async {
      final server = FakeServer({
        'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {
              'sessions': [
                {'session_id': 'old', 'cartridge': 'sat_math', 'length': 10, 'answered': 3}
              ]
            }),
        'GET /v1/practice/sessions/old/next': (r) =>
            jsonResponse(200, {'done': false, 'item': _question(), 'mode': 'adaptive'}),
      });
      final h = Harness(server, stored: signedInStore());
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.start('sat_math');
      expect(c.session!.sessionId, 'old');
      expect(server.callsTo('POST', '/v1/practice/sessions'), isEmpty);
    });

    test('a numeric answer typed offline is kept, labelled, and sent again on retry', () async {
      var online = false;
      final server = FakeServer({
        'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {'sessions': <dynamic>[]}),
        'POST /v1/practice/sessions': (r) => jsonResponse(200, {
              'session_id': 's2',
              'cartridge': 'gre_quant',
              'length': 5,
            }),
        'GET /v1/practice/sessions/s2/next': (r) => jsonResponse(
            200, {'done': false, 'item': _question(id: 'gre-1', choices: false)}),
        'POST /v1/practice/sessions/s2/answer': (r) {
          if (!online) throw const SocketException('offline');
          return jsonResponse(200, {
            'correct': true,
            'correct_answer': '3/4',
            'response': '3/4',
            'progress': {'finished': false},
          });
        },
      });
      final h = Harness(server, stored: signedInStore());
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.start('gre_quant');
      c.setTyped('3/4');
      await Future<void>.delayed(Duration.zero);
      expect(c.draftSaved, isTrue);
      expect(h.kv.data.keys.any((k) => k.startsWith('draft|s_test|practice|gre-1')), isTrue);

      await c.submit();
      expect(c.stage, PracticeStage.failed);
      expect(c.error!.isOffline, isTrue);
      expect(c.typed, '3/4'); // nothing lost

      online = true;
      await c.retry();
      expect(c.stage, PracticeStage.answered);
      expect(c.result!.correct, isTrue);
      // After the answer the draft is gone.
      expect(h.kv.data.keys.any((k) => k.startsWith('draft|')), isFalse);
    });

    test('a quota error is surfaced with the needs-a-pass flag and no retry loop', () async {
      final server = FakeServer({
        'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {'sessions': <dynamic>[]}),
        'POST /v1/practice/sessions': (r) => jsonResponse(
            402, {'detail': 'limit', 'code': 'quota_exceeded', 'reset_at': 'x'}),
      });
      final h = Harness(server, stored: signedInStore());
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.start('sat_math');
      expect(c.stage, PracticeStage.failed);
      expect(c.error!.needsPass, isTrue);
    });
  });

  group('CheckController', () {
    final bank = [
      {
        'id': 'sat-alg-001',
        'question': 'If 3x + 5 = 20, what is x?',
        'choices': {'A': '3', 'B': '5', 'C': '25/3', 'D': '15'},
        'content_area': 'Algebra',
      }
    ];

    Map<String, dynamic> result(String verdict) => {
          'verdict': verdict,
          'headline': 'h',
          'lines': [
            {'index': 0, 'text': '3x + 5 = 20', 'status': 'ok'},
            {'index': 1, 'text': '3x = 25', 'status': 'wrong'},
          ],
          'answer_status': 'incorrect',
          'question': {'question': 'q'},
        };

    test('a retry after a lost reply reuses the attempt key; changed text gets a new one', () async {
      var n = 0;
      final server = FakeServer({
        'GET /v1/cartridges/sat_math/questions': (r) => jsonResponse(200, bank),
        'POST /v1/check': (r) {
          n++;
          if (n == 1) throw const SocketException('offline');
          return jsonResponse(200, result('incorrect'));
        },
      });
      final h = Harness(server, stored: signedInStore());
      var keyNo = 0;
      final c = CheckController(
        repo: h.repo,
        drafts: h.drafts,
        accountId: () => 's_test',
        keyFactory: () => 'chkkey${++keyNo}xxxxxxxx',
      );
      await c.loadBank('sat_math');
      expect(c.bank.single.id, 'sat-alg-001');
      await c.choose(c.bank.single);

      c.setWorking('3x + 5 = 20\n3x = 25\nAnswer: C');
      await c.submit();
      expect(c.error!.isOffline, isTrue);

      await c.submit(); // same text: same key
      expect(c.result!.verdict, 'incorrect');
      final keys = server.callsTo('POST', '/v1/check').map((s) => s.json['attempt_key']).toList();
      expect(keys, ['chkkey1xxxxxxxx', 'chkkey1xxxxxxxx']);

      c.editWorking();
      c.setWorking('3x + 5 = 20\n3x = 15\nAnswer: B');
      await c.submit();
      expect(server.callsTo('POST', '/v1/check').last.json['attempt_key'], 'chkkey2xxxxxxxx');
    });

    test('a draft is restored for the same account and question', () async {
      final server = FakeServer({
        'GET /v1/cartridges/sat_math/questions': (r) => jsonResponse(200, bank),
      });
      final h = Harness(server, stored: signedInStore());
      final c1 = CheckController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c1.loadBank('sat_math');
      await c1.choose(c1.bank.single);
      c1.setWorking('3x = 15');
      await Future<void>.delayed(Duration.zero);

      // A new controller with a new in-memory store, same secure storage: the draft comes back.
      final h2 = Harness(server, stored: Map<String, String>.from(h.kv.data));
      final c2 = CheckController(repo: h2.repo, drafts: h2.drafts, accountId: () => 's_test');
      await c2.loadBank('sat_math');
      await c2.choose(c2.bank.single);
      expect(c2.working, '3x = 15');
      expect(c2.draftSaved, isTrue);

      // A different account does not see it.
      final c3 = CheckController(repo: h2.repo, drafts: h2.drafts, accountId: () => 's_other');
      await c3.loadBank('sat_math');
      await c3.choose(c3.bank.single);
      expect(c3.working, '');
    });

    test('a 402 on check is shown as a pass message, never a purchase flow', () async {
      final server = FakeServer({
        'GET /v1/cartridges/sat_math/questions': (r) => jsonResponse(200, bank),
        'POST /v1/check': (r) => jsonResponse(402, {'detail': 'x', 'code': 'quota_exceeded'}),
      });
      final h = Harness(server, stored: signedInStore());
      final c = CheckController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.loadBank('sat_math');
      await c.choose(c.bank.single);
      c.setWorking('x = 5');
      await c.submit();
      expect(c.error, isA<ApiException>());
      expect(c.error!.needsPass, isTrue);
      expect(c.error!.message, contains('website'));
    });
  });

  group('DraftStore', () {
    test('sign-out clears every draft of the account and no other', () async {
      final h = Harness(FakeServer());
      await h.drafts.persist('s_a', 'check', 'q1', 'aaa');
      await h.drafts.persist('s_a', 'practice', 'q2', 'bbb');
      await h.drafts.persist('s_b', 'check', 'q1', 'ccc');
      await h.drafts.clearAccount('s_a');
      expect(await h.drafts.load('s_a', 'check', 'q1'), isNull);
      expect(await h.drafts.load('s_a', 'practice', 'q2'), isNull);
      expect(await h.drafts.load('s_b', 'check', 'q1'), 'ccc');
    });

    test('AppState.signOut removes tokens and drafts and tells the server', () async {
      final server = FakeServer({
        'POST /v1/auth/logout': (r) => jsonResponse(200, {'signed_out': true}),
      });
      final h = Harness(server, stored: signedInStore());
      await h.api.tokens.load();
      await h.drafts.persist('s_test', 'check', 'q1', 'secret working');
      await h.app.signOut();
      await Future<void>.delayed(Duration.zero); // the server is told in the background
      expect(h.tokens.hasSession, isFalse);
      expect(h.kv.data.keys.where((k) => k.startsWith('draft|')), isEmpty);
      expect(server.callsTo('POST', '/v1/auth/logout').single.json['refresh_token'], 'refresh-1');
    });
  });
}
