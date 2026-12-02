from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text()


def test_mock_cta_only_exists_when_backend_returns_a_format():
    assert 'const fmt=f[S.exam]||[];' in HTML
    assert '${fmt.length?`' in HTML
    assert 'A full mock simulation is not available for' in HTML
    assert 'Start practice simulation' in HTML
    assert 'official exam component or an official score' in HTML


def test_check_working_is_limited_to_supported_math_exams():
    assert 'new Set(["sat_math","act_math","gre_quant","gmat_quant"])' in HTML
    # v0.22.1: the exam toolkit already offers the check; Round 5 A3 keeps it among the five quick actions
    assert 'canCheckWorking(S.exam)?`<li class="row"><div class="grow"><b>Check my working</b>' in HTML      # Round 5 A3: the five quick actions stay
    assert '${!g.correct&&canCheckWorking(g.cartridge||S.exam)?' in HTML
    # v0.19: a withdrawn question (not scored) offers no working check either
    assert '${!q.withdrawn&&!q.correct&&canCheckWorking(r.cartridge||S.exam)?' in HTML
    # B1 (1 Dec): after a wrong answer, "Show me where I went wrong" is the one primary button (practice, baseline and
    # mock review); the fix-drill actions stay, as secondary
    assert HTML.count('Show me where I went wrong') == 2
    assert '<button class="btn hi" id="checkwork">' in HTML
    assert '<button class="btn hi" data-check-item=' in HTML
    assert 'const side=[...fb.querySelectorAll("#fixnow,#beatthis,#talk,#talk+p,.qacts")]' in HTML


def test_mistake_actions_are_targeted_to_the_recorded_misconception():
    # v0.22.1: the recorded misconception opens its Fix my mistakes record; a lone twin only as a fallback
    assert 'beatMistake(g.cartridge||S.exam,beat.dataset.misconception,beat.dataset.twin)' in HTML
    assert 'mode:"targeted",length:1,item_id:twinId,misconception:misconception||null' in HTML
    assert 'data-beat-twin=' in HTML
    assert 'Practise this exact mistake' in HTML
    # v0.10: the notebook is driven by the learning engine; each action targets the recorded
    # misconception and progress shows the full mastery ladder (twins, review, transfer)
    assert 'data-fix="${m.id}" data-misconception="${esc(m.misconception)}"' in HTML
    assert '["transfer","A different kind of question"]' in HTML
    assert 'a hinted answer does not count as proof' in HTML


def test_photo_review_recovery_and_large_phone_image_handling_are_present():
    assert 'file.size>25*1024*1024' in HTML
    assert 'const max=2000' in HTML
    assert 'pz_photo_review' in HTML
    assert 'if(savedPreview&&C.mode==="photo")' in HTML
    assert 'Compare with your original page' in HTML


def test_mobile_exam_layout_has_wrapping_and_small_screen_rules():
    assert '.etop{justify-content:space-between;flex-wrap:wrap}' in HTML
    assert '@media (max-width:760px)' in HTML
    assert '@media (max-width:380px)' in HTML


def test_check_ui_disables_unavailable_modes_and_explains_consent_gate():
    assert 'const modeAllowed=C.mode==="both"?(photoAllowed&&typedAllowed):C.mode==="photo"||C.mode==="ink"?photoAllowed:typedAllowed;' in HTML   # v0.22.1: the pad reads like a photo
    assert '${remaining<=0||!modeAllowed?"disabled":""}' in HTML
    assert 'AI-assisted typed checking is disabled until age is verified' in HTML
    assert 'Photo checking is not configured for this deployment yet' in HTML
