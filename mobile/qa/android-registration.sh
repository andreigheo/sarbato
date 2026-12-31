#!/bin/bash
# Run only against the dedicated localQa package and local Mailpit.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/Android/Sdk/platform-tools:$PATH" ANDROID_SERIAL=emulator-5580
[[ $(adb emu avd name | head -1 | tr -d '\r') == Sarbato ]]
[[ $(adb shell getprop sys.boot_completed) == 1 ]]
if [[ ( ${1:-} == event-types-resume || ${1:-} == identity-resume ) && $# == 3 ]]; then
    python3 -B mobile/qa/android-"$1".py "$2" "$3"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
if [[ ${1:-} == vendor-resume && $# == 3 ]]; then
    python3 -B mobile/qa/android-vendor-resume.py "$2" "$3"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
if [[ ${1:-} == team-signout && $# == 3 ]]; then
    python3 -B mobile/qa/android-team-signout.py "$2" "$3"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
if [[ ${1:-} == event-list-signout && $# == 3 ]]; then
    python3 -B mobile/qa/android-event-list-signout.py "$2" "$3"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
if [[ ${1:-} == workspace-cleanup && $# == 3 ]]; then
    python3 -B mobile/qa/android-workspace-cleanup.py "$2" "$3"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
# Resume cleanup after a terminated offline test only with its exact relay port.
if [[ ${1:-} == offline-cleanup && $# == 2 ]]; then
    [[ $2 =~ ^[0-9]{5}$ ]]
    python3 -B mobile/qa/android-offline.py cleanup "$2"
    adb shell wm size reset
    adb shell wm density reset
    exit 0
fi
[[ $(adb shell wm size) == "Physical size: 720x1560" ]]
[[ $(adb shell wm density) == "Physical density: 320" ]]
[[ $(adb reverse --list) != *tcp:4000* ]]
out=$(mktemp -d /tmp/sarbato-registration-XXXXXX)
echo "$out"
anim=$(adb shell settings get global animator_duration_scale)
font=$(adb shell settings get system font_scale)
night=$(adb shell cmd uimode night | awk '{print $NF}')
keyboard=$(adb shell settings get secure show_ime_with_hard_keyboard)
restore() {
    adb shell settings put global animator_duration_scale "$anim"
    adb shell settings put system font_scale "$font"
    adb shell cmd uimode night "$night"
    if [[ $keyboard == null ]]; then adb shell settings delete secure show_ime_with_hard_keyboard
    else adb shell settings put secure show_ime_with_hard_keyboard "$keyboard"; fi
    adb shell wm size reset
    adb shell wm density reset
}
printf '%s\n' "$anim" "$font" "$night" "$keyboard" > "$out/device-settings.txt"
trap restore EXIT
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell settings put secure show_ime_with_hard_keyboard 0
adb shell settings put global animator_duration_scale 0
adb shell settings put system font_scale 1.0
adb shell cmd uimode night no
adb shell wm size 500x1055
adb shell wm density 200
sleep 2
status=0
if [[ $# == 0 ]]; then set -- form privacy rotation ime layout accessibility links errors api limit; fi
for check in "$@"; do
    case "$check" in
        launch-reference)
            mkdir "$out/$check"
            pkg=ro.sarbato.mobile.localqa
            installed=$(adb shell 'sha256sum $(pm path ro.sarbato.mobile.localqa | cut -d: -f2)' | cut -d' ' -f1)
            [[ "$installed" == "$(sha256sum mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk | cut -d' ' -f1)" ]]
            echo "M001 localQa SHA-256 $installed"
            adb shell settings put global animator_duration_scale 10
            adb shell am start -S -W -n "$pkg/ro.sarbato.mobile.LaunchActivity"
            sleep .25
            adb exec-out screencap -p > "$out/$check/M001.png"
            sleep 6
            adb shell settings put global animator_duration_scale 0
            adb shell uiautomator dump /sdcard/sarbato-launch-reference.xml >/dev/null
            adb exec-out cat /sdcard/sarbato-launch-reference.xml > "$out/$check/welcome.xml"
            grep -q 'Creează un cont' "$out/$check/welcome.xml" && grep -q 'Conectează-te' "$out/$check/welcome.xml" || status=1
            adb exec-out screencap -p > "$out/$check/M002.png" ;;
        contract-pdf) python3 -B mobile/qa/android-contract-flow.py "$out/$check" pdf || status=1 ;;
        contract-revision)
            python3 -B mobile/qa/android-contract-flow.py "$out/$check" revision || status=1 ;;
        platform-services-readonly|platform-moderation-empty|platform-operations-readonly)
            adb shell wm size 500x1054
            sleep 2
            mobile/qa/android-isolated-db.sh "--$check" "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        platform-support-readonly)
            adb shell wm size 500x1056
            sleep 2
            mobile/qa/android-isolated-db.sh "--$check" "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        platform-flow)
            adb shell wm size 500x1056
            sleep 2
            mobile/qa/android-isolated-db.sh --platform-readonly "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        export-access-late)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-export-access.py "$out/$check" after-transfer || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        scan-save)
            adb shell wm size 500x1056
            sleep 2
            mobile/qa/android-isolated-db.sh python3 -B mobile/qa/android-isolated-storage.py python3 -B mobile/qa/android-scan-save.py "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        campaign-result-flow)
            adb shell wm size 500x1057
            sleep 2
            mobile/qa/android-isolated-db.sh python3 -B mobile/qa/android-isolated-storage.py \
                python3 -B mobile/qa/android-campaign-result-flow.py "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        favorites-profile)
            adb shell wm size 500x1057
            sleep 2
            mobile/qa/android-isolated-db.sh python3 -B mobile/qa/android-isolated-storage.py \
                python3 -B mobile/qa/android-favorites-flow.py "$out/$check" profile || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        favorites-flow)
            mobile/qa/android-isolated-db.sh python3 -B mobile/qa/android-isolated-storage.py \
                python3 -B mobile/qa/android-favorites-flow.py "$out/$check" || status=1 ;;
        summary-logout) python3 -B mobile/qa/android-test-logout.py summary ;;
        test-logout) python3 -B mobile/qa/android-test-logout.py ;;
        history-flow|rfq-flow) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        recipient-qr)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-recipient-links.py "$out/$check" qr || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        event-types-dialog|event-types-profiles) python3 -B mobile/qa/android-event-types.py "$out/$check" "${check#event-types-}" || status=1 ;;
        identity-keyboard) python3 -B mobile/qa/android-identity-keyboard.py "$out/$check" || status=1 ;;
        summary-offline) python3 -B mobile/qa/android-budget-offline.py "$out/$check" summary || status=1 ;;
        summary-expiry) python3 -B mobile/qa/android-budget-expiry.py "$out/$check" summary || status=1 ;;
        summary-conflict) python3 -B mobile/qa/android-budget-conflict.py "$out/$check" summary || status=1 ;;
        summary-access) python3 -B mobile/qa/android-budget-access.py "$out/$check" summary || status=1 ;;
        preferences-access|preferences-expiry|preferences-inflight) python3 -B "mobile/qa/android-budget-${check#preferences-}.py" "$out/$check" preferences || status=1 ;;
        summary-layout|summary-focus) python3 -B mobile/qa/android-summary-profile.py "$out/$check" "${check#summary-}" || status=1 ;;
        summary-moment) python3 -B mobile/qa/android-summary-moment.py "$out/$check" || status=1 ;;
        preferences-layout|preferences-focus|preferences-expanded) python3 -B mobile/qa/android-preferences-profile.py "$out/$check" "${check#preferences-}" || status=1 ;;
        budget-keyboard|budget-paste) python3 -B mobile/qa/android-budget-profile.py "$out/$check" "${check#budget-}" || status=1 ;;
        budget-expiry-conflict) python3 -B mobile/qa/android-budget-expiry.py "$out/$check" conflict || status=1 ;;
        budget-expiry-switch) python3 -B mobile/qa/android-budget-expiry.py "$out/$check" switch || status=1 ;;
        tab-conference|tab-budget|tab-replies|more-restricted|more-large|recovery-isolation|recovery-limited|household) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        budget-expiry|budget-inflight|budget-offline|budget-conflict|budget-access|budget-clear|budget-legacy|more-menu|identity-wedding|identity-conflict|event-types|event-recovery|location-address|location-profile|location-return|location-picker|budget-decimals|budget-return|budget-profile|setup-budget|budget-prefill|preferences-plan|preferences-keyboard|preferences-recovery|setup-preferences|setup-priorities|summary-recovery|setup-summary) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        conference) python3 -B mobile/qa/android-conference.py "$out/conference" || status=1 ;;
        manual-baptism|manual-birthday|manual-anniversary|manual-corporate|manual-private-party|manual-festival|manual-fundraiser|manual-other)
            kind=${check#manual-}
            python3 -B mobile/qa/android-manual-event.py "$out/$check" "${kind//-/_}" || status=1 ;;
        conference-full) python3 -B mobile/qa/android-conference-full.py "$out/$check" || status=1 ;;
        expense-access|expense-access-offline)
            adb shell wm size 500x1056
            sleep 2
            args=()
            if [[ "$check" == expense-access-offline ]]; then args=(offline); fi
            python3 -B mobile/qa/android-expense-access.py "$out/$check" "${args[@]}" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        applied-home-access|applied-home-offline|applied-home-expiry|applied-home-reader|applied-home-links|applied-home-phone|applied-home-compact|applied-home-tall|applied-home-landscape) python3 -B mobile/qa/android-applied-home.py "$out/$check" "$check" || status=1 ;;
        generation-venue) python3 -B mobile/qa/android-generation-flow.py "$out/$check" venue || status=1 ;;
        generation-timeout|generation-reader|generation-phone|generation-tall|generation-compact|generation-landscape) python3 -B mobile/qa/android-generation-flow.py "$out/$check" "${check#generation-}" || status=1 ;;
        generation-resume-wait) python3 -B mobile/qa/android-generation-flow.py "$out/$check" resume-wait || status=1 ;;
        generation-progress) python3 -B mobile/qa/android-generation-flow.py "$out/$check" progress || status=1 ;;
        generation-summary) python3 -B mobile/qa/android-generation-flow.py "$out/$check" summary || status=1 ;;
        generation-flow) python3 -B mobile/qa/android-generation-flow.py "$out/generation-flow" || status=1 ;;
        generation-recovery) python3 -B mobile/qa/android-generation-flow.py "$out/$check" recovery || status=1 ;;
        recovery-manual|recovery-home|recovery-expiry|recovery-access|recovery-access-offline|recovery-first|recovery-exit|recovery-discard|recovery-phone|recovery-compact|recovery-compact-retry|recovery-tall|recovery-landscape|recovery-reader) python3 -B mobile/qa/android-generation-flow.py "$out/$check" "$check" || status=1 ;;
        assistant-proposal-flow|assistant-reject|assistant-loss|assistant-compose|guest-return|guest-companion|guest-groups|guide-closed|rules-flow|vendors-flow|invitation-links-flow) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        guide-table) python3 -B mobile/qa/android-guest-guide-flow.py "$out/$check" table || status=1 ;;
        guest-draft) python3 -B mobile/qa/android-guest-return.py "$out/$check" draft || status=1 ;;
        guest-summary) python3 -B mobile/qa/android-guest-flow.py "$out/$check" summary || status=1 ;;
        catalog-rotate) python3 -B mobile/qa/android-catalog-rotate.py "$out/$check" || status=1 ;;
        people-extended|people-race|studio-retain|studio-restore|guest-manual|catalog-filters|catalog-combined|catalog-loading|catalog-birthday|catalog-conference|catalog-baptism|moments-editor-flow|expenses-flow)
            adb shell wm size 500x1056
            sleep 2
            case "$check" in
                studio-retain|studio-restore) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
                people-race) python3 -B mobile/qa/android-people-flow.py "$out/$check" race || status=1 ;;
                people-extended) python3 -B mobile/qa/android-people-flow.py "$out/$check" extended || status=1 ;;
                guest-manual) python3 -B mobile/qa/android-guest-flow.py "$out/$check" manual || status=1 ;;
                moments-editor-flow) python3 -B mobile/qa/android-moments-editor-flow.py "$out/$check" extended || status=1 ;;
                expenses-flow) python3 -B mobile/qa/android-budget-flow.py "$out/$check" expenses || status=1 ;;
                catalog-*) python3 -B mobile/qa/android-catalog-flow.py "$out/$check" "${check#catalog-}" || status=1 ;;
            esac
            adb shell wm size 500x1055
            sleep 2 ;;
        generation-overlap) python3 -B mobile/qa/android-generation-flow.py "$out/$check" overlap || status=1 ;;
        generation-conflict) python3 -B mobile/qa/android-generation-flow.py "$out/$check" conflict || status=1 ;;
        proposal-access|proposal-expiry|proposal-offline|proposal-reject|proposal-reader|proposal-keyboard|proposal-portrait|proposal-compact|proposal-landscape) python3 -B mobile/qa/android-generation-flow.py "$out/$check" "$check" || status=1 ;;
        generation-order) python3 -B mobile/qa/android-generation-flow.py "$out/$check" order || status=1 ;;
        generation-background) python3 -B mobile/qa/android-generation-flow.py "$out/$check" background || status=1 ;;
        generation-apply-loss) python3 -B mobile/qa/android-generation-flow.py "$out/$check" apply-loss || status=1 ;;
        generation-selection) python3 -B mobile/qa/android-generation-flow.py "$out/$check" selection || status=1 ;;
        plan-phases) python3 -B mobile/qa/android-plan-phases.py "$out/$check" || status=1 ;;
        plan-milestone) python3 -B mobile/qa/android-plan-phases.py "$out/$check" milestone || status=1 ;;
        plan-invitation) python3 -B mobile/qa/android-plan-phases.py "$out/$check" invitation || status=1 ;;
        plan-blockers) python3 -B mobile/qa/android-plan-blockers.py "$out/$check" || status=1 ;;
        plan-start) python3 -B mobile/qa/android-plan-start.py "$out/$check" || status=1 ;;
        plan-recalculation) python3 -B mobile/qa/android-plan-recalculation.py "$out/$check" || status=1 ;;
        plan-race) python3 -B mobile/qa/android-plan-race.py "$out/$check" || status=1 ;;
        calendar-draft) python3 -B mobile/qa/android-calendar-draft.py "$out/$check" || status=1 ;;
        program-share) python3 -B mobile/qa/android-program-share.py "$out/$check" || status=1 ;;
        program-midnight) python3 -B mobile/qa/android-program-midnight.py "$out/$check" || status=1 ;;
        program-allday) python3 -B mobile/qa/android-program-allday.py "$out/$check" || status=1 ;;
        context-list) python3 -B mobile/qa/android-context-list.py "$out/$check" || status=1 ;;
        context-list-profiles|context-list-revocation)
            python3 -B mobile/qa/android-context-list.py "$out/$check" "${check#context-list-}" || status=1 ;;
        event-list-offline) python3 -B mobile/qa/android-event-list-offline.py "$out/$check" || status=1 ;;
        event-list) python3 -B mobile/qa/android-event-list.py "$out/$check" || status=1 ;;
        event-list-profiles) python3 -B mobile/qa/android-event-list.py "$out/$check" profiles || status=1 ;;
        search-multi) python3 -B mobile/qa/android-search-multi.py "$out/$check" || status=1 ;;
        search-access) python3 -B mobile/qa/android-search-access.py "$out/$check" || status=1 ;;
        search-task-revoke|search-contacts|search-retry|search-reader|search-profiles|search-session|search-household|search-phases|search-document|search-payments|search-keyboard|notifications-return|notifications-access|search-document-access|search-payment-access|search-task-update|search-group-change|search-group-access|search-partial|search-couple|history-access|history-compact|team-concept|search-rotate-ime|search-task-background|search-task-editor|search-payment-inflight|document-notice-access|household-seating)
            python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        notifications-self-access) python3 -B mobile/qa/android-notifications-access.py "$out/$check" self || status=1 ;;
        search-vendors|search-concept)
            mobile/qa/android-isolated-db.sh python3 -B mobile/qa/android-isolated-storage.py \
                python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        vendor-offer-flow)
            adb shell wm size 500x1052
            sleep 2
            python3 -B mobile/qa/android-vendor-offer-flow.py "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        guest-illustrated) python3 -B mobile/qa/android-guest-flow.py "$out/$check" illustrated || status=1 ;;
        guest-menus-size) python3 -B mobile/qa/android-guest-options-flow.py "$out/$check" group-menus || status=1 ;;
        day-reports) python3 -B mobile/qa/android-day-reports.py "$out/$check" || status=1 ;;
        report-program|report-attendance|report-contacts|report-incidents|report-manifest) python3 -B mobile/qa/android-day-reports.py "$out/$check" "${check#report-}" || status=1 ;;
        gallery-return) python3 -B mobile/qa/android-gallery-return.py "$out/$check" || status=1 ;;
        guest-photos-return)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-guest-guide-flow.py "$out/guest-guide-flow" photos || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        canvas-signout-[0-9]*) python3 -B mobile/qa/android-canvas-signout.py "${check#canvas-signout-}" || status=1 ;;
        gallery-moderation) python3 -B mobile/qa/android-gallery-flow.py "$out/$check" moderation || status=1 ;;
        decor-boards) python3 -B mobile/qa/android-decor-flow.py "$out/$check" boards || status=1 ;;
        archive-access) python3 -B mobile/qa/android-archive-access.py "$out/$check" || status=1 ;;
        archive-status|installment-balance|video-poster|countdown-only|location-save)
            adb shell wm size 500x1056
            sleep 2
            case "$check" in
                installment-balance) python3 -B mobile/qa/android-installment-balance.py "$out/$check" || status=1 ;;
                archive-status) python3 -B mobile/qa/android-closing-flow.py "$out/$check" archive || status=1 ;;
                location-save) python3 -B mobile/qa/android-location-flow.py "$out/location-flow" save || status=1 ;;
                video-poster) python3 -B mobile/qa/android-video-flow.py "$out/$check" poster || status=1 ;;
                countdown-only) python3 -B mobile/qa/android-countdown-gallery-flow.py "$out/$check" countdown || status=1 ;;
            esac
            adb shell wm size 500x1055
            sleep 2 ;;
        transfer-accommodation|transfer-transport)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-section-transfer.py "$out/$check" "${check#transfer-}" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        section-attendance|section-details|section-blocks)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-section-flow.py "$out/$check" "${check#section-}" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        budget-edit-flow|beta-flow) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        arrival-flow|invitation-withdraw)
            if [[ $check == arrival-flow ]]; then
                adb shell wm size 500x1050
                sleep 2
                python3 -B mobile/qa/android-arrival-flow.py "$out/$check" || status=1
            else
                adb shell wm size 500x1056
                sleep 2
                python3 -B mobile/qa/android-invitation-update-flow.py "$out/$check" withdraw || status=1
            fi
            adb shell wm size 500x1055
            sleep 2 ;;
        recipient-links|section-transfer|section-colors|reschedule-flow|location-flow|thanks-flow|ornament-flow|section-options-flow|cover-photo-flow|photo-denied|countdown-gallery-flow|video-flow|guest-guide-flow|guest-envelope-flow|studio-blocks-flow|scan-flow|scan-camera-unavailable|scan-camera-virtual|vendor-reply-flow|vendor-contract-flow|vendor-services-flow|vendor-plan-flow|vendor-contact-flow|sync-flow|invitation-update-flow|gallery-flow|documents-flow|scan-access|export-access|palette-flow|decor-palette-flow|decor-flow|expense-split-flow|model-flow|guest-options-flow|opening-flow|studio-offline-flow)
            adb shell wm size 500x1056
            sleep 2
            python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        studio-free|studio-billing-flow|billing-selection-flow|import-flow|import-xlsx|import-repeat|import-limit|menu-detail|guest-reveal-flow|guest-direct|guest-panels)
            adb shell wm size 500x1281
            sleep 2
            case "$check" in
                guest-direct|guest-panels) python3 -B mobile/qa/android-guest-reveal-flow.py "$out/$check" "${check#guest-}" || status=1 ;;
                guest-reveal-flow) python3 -B mobile/qa/android-guest-reveal-flow.py "$out/$check" || status=1 ;;
                menu-detail) python3 -B mobile/qa/android-menu-flow.py "$out/$check" detail || status=1 ;;
                import-repeat) python3 -B mobile/qa/android-import-flow.py "$out/$check" repeat || status=1 ;;
                import-limit) python3 -B mobile/qa/android-import-limit.py "$out/$check" || status=1 ;;
                import-xlsx) python3 -B mobile/qa/android-import-flow.py "$out/$check" xlsx || status=1 ;;
                studio-free) python3 -B mobile/qa/android-studio-billing-flow.py "$out/$check" free || status=1 ;;
                studio-billing-flow|billing-selection-flow|import-flow) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
            esac
            adb shell wm size 500x1055
            sleep 2 ;;
        seating-group-flow|team-management-flow|team-loss|team-keyboard|team-rotate|team-rotate-loss|team-response-loss|team-preserve|team-actor-conflict|team-private-reinvite|team-invite-compact|team-invite-reader|team-invite-retry|team-invite-bootstrap-retry|team-invite-revoke|team-invite-tall|team-rights-conflict|team-rotate-offline|team-rotate-offline-tasks|team-rotate-changed|team-transfer-revoke|team-panel-reader|team-private-return|team-panel-rotate|team-private|team-partial|team-inflight|team-panel-profiles|team-management-race|rfq-withdrawal-flow)
            adb shell wm size 500x1057
            sleep 2
            if [[ "$check" == team-management-race ]]; then
                python3 -B mobile/qa/android-team-management-flow.py "$out/$check" race || status=1
            elif [[ "$check" == team-invite-bootstrap-retry ]]; then
                python3 -B mobile/qa/android-team-invite-retry.py "$out/$check" bootstrap || status=1
            else
                python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1
            fi
            adb shell wm size 500x1055
            sleep 2 ;;
        rsvp-conflict)
            adb shell wm size 500x1058
            sleep 2
            python3 -B mobile/qa/android-rsvp-conflict.py "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        guest-options-organizer)
            adb shell wm size 500x1058
            sleep 2
            python3 -B mobile/qa/android-guest-options-flow.py "$out/$check" organizer || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        studio-active|studio-revocation|studio-revocation-back|day-zone|incident-detail|day-edit|risk-edit|studio-plan-flow|cover-photo-save|day-shift|cover-type-flow|simulation-signature|simulation-payment|simulation-denied|decor-images-size|decor-images-share)
            case "$check" in
                studio-revocation) height=1054; script=studio-revocation; args=() ;;
                studio-revocation-back) height=1054; script=studio-revocation; args=(back) ;;
                studio-active) height=1054; script=studio-plan-flow; args=(active) ;;
                studio-plan-flow) height=1054; script=studio-plan-flow; args=() ;;
                cover-photo-save) height=1056; script=cover-photo-flow; args=(save) ;;
                decor-images-size) height=1055; script=decor-images-size; args=() ;;
                decor-images-share) height=1056; script=decor-images-size; args=(share) ;;
                incident-detail|day-edit) height=1050; script="$check"; args=() ;;
                risk-edit) height=1054; script="$check"; args=() ;;
                day-zone) height=1050; script=day-checks-flow; args=(zone) ;;
                day-shift) height=1050; script=day-checks-flow; args=(shift) ;;
                cover-type-flow) height=1057; script=cover-type-flow; args=() ;;
                simulation-*) height=1056; script=simulation-flow; args=("${check#simulation-}") ;;
            esac
            adb shell wm size "500x$height"
            sleep 2
            python3 -B "mobile/qa/android-$script.py" "$out/$check" "${args[@]}" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        travel-overlap|travel-overlap-transport|travel-overlap-stay)
            adb shell wm size 500x1281
            sleep 2
            case "$check" in
                travel-overlap) python3 -B mobile/qa/android-travel-overlap.py "$out/$check" || status=1 ;;
                *) python3 -B mobile/qa/android-travel-overlap.py "$out/$check" "${check##*-}" || status=1 ;;
            esac
            adb shell wm size 500x1055
            sleep 2 ;;
        day-detail|risk-detail|travel-detail)
            case "$check" in
                day-detail) adb shell wm size 500x1050 ;;
                risk-detail) adb shell wm size 500x1054 ;;
                travel-detail) adb shell wm size 500x1281 ;;
            esac
            sleep 2
            python3 -B "mobile/qa/android-${check%-detail}-flow.py" "$out/$check" detail || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        booking-offer|campaign-schedule)
            adb shell wm size 500x1057
            sleep 2
            if [[ $check == booking-offer ]]; then
                python3 -B mobile/qa/android-booking-flow.py "$out/$check" offer || status=1
            else
                python3 -B mobile/qa/android-campaign-schedule.py "$out/$check" || status=1
            fi
            adb shell wm size 500x1055
            sleep 2 ;;
        seats-flow)
            adb shell wm size 500x1057
            sleep 2
            python3 -B mobile/qa/android-logistics-flow.py "$out/seats-flow" seats || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        people-flow) python3 -B mobile/qa/android-people-flow.py "$out/people-flow" || status=1 ;;
        settings-flow) python3 -B mobile/qa/android-settings-flow.py "$out/settings-flow" || status=1 ;;
        home-invitation) python3 -B mobile/qa/android-home-invitation.py "$out/$check" || status=1 ;;
        home-populated) python3 -B mobile/qa/android-home-invitation.py "$out/$check" populated || status=1 ;;
        dark-home-flow)
            adb shell wm size 500x1054
            sleep 2
            python3 -B mobile/qa/android-dark-home-flow.py "$out/$check" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        settings-privacy)
            adb shell wm size 500x1054
            sleep 2
            python3 -B mobile/qa/android-settings-flow.py "$out/settings-privacy" privacy || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        schedule-flow) python3 -B mobile/qa/android-budget-flow.py "$out/schedule-flow" scheduled || status=1 ;;
        canvas-conflict) python3 -B mobile/qa/android-canvas-return.py "$out/$check" conflict || status=1 ;;
        canvas-revocation) python3 -B mobile/qa/android-studio-revocation.py "$out/$check" canvas || status=1 ;;
        canvas-second-home) python3 -B mobile/qa/android_canvas_second_home.py "$out/$check" || status=1 ;;
        canvas-offline) python3 -B mobile/qa/android-canvas-offline.py "$out/$check" || status=1 ;;
        canvas-expiry) python3 -B mobile/qa/android_canvas_expiry.py "$out/$check" || status=1 ;;
        canvas-order)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-canvas-flow.py "$out/$check" order || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        canvas-return) python3 -B mobile/qa/android-canvas-return.py "$out/$check" || status=1 ;;
        canvas-name) python3 -B mobile/qa/android-canvas-flow.py "$out/$check" name || status=1 ;;
        canvas-profiles|canvas-talkback|canvas-tabs|canvas-switch) python3 -B mobile/qa/android-canvas-flow.py "$out/$check" "${check#canvas-}" || status=1 ;;
        canvas-format)
            adb shell wm size 500x1057
            sleep 2
            python3 -B mobile/qa/android-canvas-flow.py "$out/canvas-format" format || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        canvas-flow)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-canvas-flow.py "$out/canvas-flow" || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        isolation-flow) python3 -B mobile/qa/android-isolation-flow.py "$out/isolation-flow" || status=1 ;;
        first-access|second-access) python3 -B mobile/qa/android-budget-access.py "$out/$check" "$check" || status=1 ;;
        second-inflight|second-focus|second-remote|second-links|second-phone|second-compact|second-tall|second-landscape|second-reader|second-offline|second-expiry|first-remote|first-links|first-phone|first-tall|first-compact|first-landscape|first-reader|first-offline|first-expiry) python3 -B mobile/qa/android-resume-home.py "$out/$check" "$check" || status=1 ;;
        resume-first) python3 -B mobile/qa/android-resume-flow.py "$out/$check" first || status=1 ;;
        resume-visual) python3 -B mobile/qa/android-resume-flow.py "$out/$check" visual || status=1 ;;
        wedding-flow) python3 -B mobile/qa/android-resume-flow.py "$out/wedding-flow" wedding || status=1 ;;
        resume-flow) python3 -B mobile/qa/android-resume-flow.py "$out/resume-flow" || status=1 ;;
        logistics-flexible) python3 -B mobile/qa/android-logistics-flow.py "$out/logistics-flexible" flexible || status=1 ;;
        day-checks-flow|offer-comparison-flow|creative-flow|booking-flow|travel-flow|logistics-flow|vendor-invite-flow|vendor-profile-flow|agenda-flow|notifications-flow|menu-flow|day-flow|closing-flow|review-flow|attendance-flow|contract-flow|contract-search|preflight-flow|guest-pass-flow) python3 -B "mobile/qa/android-$check.py" "$out/$check" || status=1 ;;
        risk-flow) python3 -B mobile/qa/android-risk-flow.py "$out/risk-flow" || status=1 ;;
        studio-extended|distribution-extended)
            adb shell wm size 500x1056
            sleep 2
            if [[ $check == studio-extended ]]; then
                python3 -B mobile/qa/android-studio-flow.py "$out/studio-extended" conflict extended || status=1
            else
                python3 -B mobile/qa/android-distribution-flow.py "$out/distribution-extended" extended || status=1
            fi
            adb shell wm size 500x1055
            sleep 2 ;;
        distribution-flow) python3 -B mobile/qa/android-distribution-flow.py "$out/distribution-flow" || status=1 ;;
        studio-conflict) python3 -B mobile/qa/android-studio-flow.py "$out/studio-conflict" conflict || status=1 ;;
        studio-flow) python3 -B mobile/qa/android-studio-flow.py "$out/studio-flow" || status=1 ;;
        conversation-flow) python3 -B mobile/qa/android-conversation-flow.py "$out/conversation-flow" || status=1 ;;
        plan-flow) python3 -B mobile/qa/android-plan-flow.py "$out/plan-flow" || status=1 ;;
        budget-flow) python3 -B mobile/qa/android-budget-flow.py "$out/budget-flow" || status=1 ;;
        guest-extended)
            adb shell wm size 500x1056
            sleep 2
            python3 -B mobile/qa/android-guest-flow.py "$out/guest-extended" extended || status=1
            adb shell wm size 500x1055
            sleep 2 ;;
        guest-flow) python3 -B mobile/qa/android-guest-flow.py "$out/guest-flow" || status=1 ;;
        team-expired) python3 -B mobile/qa/android-team-expired.py "$out/$check" || status=1 ;;
        vendor-invite-profiles|vendor-invite-unavailable|vendor-invite-loss-accept|vendor-invite-loss-decline) python3 -B mobile/qa/android-vendor-invite-flow.py "$out/$check" "${check#vendor-invite-}" || status=1 ;;
        restricted-signout) python3 -B mobile/qa/android-restricted-signout.py || status=1 ;;
        restricted-delay|restricted-return|restricted-profiles|restricted-foreground) python3 -B mobile/qa/android-team-decline.py "$out/$check" "$check" || status=1 ;;
        team-loss-accept|team-loss-decline|team-profiles|team-limit|team-concurrent) python3 -B mobile/qa/android-team-decline.py "$out/$check" "${check#team-}" || status=1 ;;
        team-decline) python3 -B mobile/qa/android-team-decline.py "$out/$check" || status=1 ;;
        team-flow) python3 -B mobile/qa/android-team-flow.py "$out/team-flow" || status=1 ;;
        workspace-tour) python3 -B mobile/qa/android-workspace-tour.py "$out/workspace-tour" || status=1 ;;
        offline) python3 -B mobile/qa/android-offline.py "$out/offline" reference || status=1 ;;
        offline-reference|offline-actions|offline-revoked|offline-profiles|offline-layout|offline-accessibility|offline-compact) python3 -B mobile/qa/android-offline.py "$out/offline" "${check#offline-}" || status=1 ;;
        expired-session-reference|expired-session-actions|expired-session-profiles|expired-session-layout|expired-session-accessibility|expired-session-ime|expired-session-offline) python3 -B mobile/qa/android-expired-session.py "$out/expired" "${check#expired-session-}" || status=1 ;;
        invalid-login-reference|invalid-login-ime|invalid-login-accessibility|invalid-login-layout|invalid-login-profiles|invalid-login-actions|invalid-login-offline) python3 -B mobile/qa/android-invalid-login.py "$out/incorrect" "${check#invalid-login-}" || status=1 ;;
        changed-reference|changed-profiles|changed-api|changed-actions|changed-process|changed-optout) python3 -B mobile/qa/android-changed.py "$out/changed" "${check#changed-}" || status=1 ;;
        password-new-reference|password-new-layout|password-new-accessibility|password-new-ime) python3 -B mobile/qa/android-new-password.py "$out/new-password" --check "${check#password-new-}" || status=1 ;;
        password-reset-api|password-reset-links|password-reset-editor|password-reset-offline|password-reset-limit|password-reset-done|password-reset-process|password-reset-kill|password-reset-windows|password-reset-peer) python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        password-reset-expired) python3 -B mobile/qa/android-password-reset-expired.py "${SARBATO_M033_FILE:?}" || status=1 ;;
        reset-sent-reference|reset-sent-layout|reset-sent-accessibility|reset-sent-inbox|reset-sent-no-mail) python3 -B mobile/qa/android-reset-sent.py "$out/receipt" --check "${check#reset-sent-}" || status=1 ;;
        reset-alternate|reset-resend|reset-resend-offline|reset-reopen|reset-resume|reset-lost) python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        reset-resend-kill) python3 -B mobile/qa/android-reset-resend-offline.py --kill || status=1 ;;
        reset-resend-prepare) python3 -B mobile/qa/android-reset-resend.py --prepare || status=1 ;;
        reset-reference|reset-layout|reset-accessibility|reset-ime) python3 -B mobile/qa/android-reset.py "$out/reset" --check "${check#reset-}" || status=1 ;;
        reset-errors) python3 -B mobile/qa/android-magic-errors.py "$out/reset" --reset || status=1 ;;
        reset-interrupted) python3 -B mobile/qa/android-reset-interrupted.py || status=1 ;;
        reset-editor) python3 -B mobile/qa/android-reset-editor.py || status=1 ;;
        reset-api) python3 -B mobile/qa/android-reset-api.py || status=1 ;;
        clock-interrupted|clock-recreate|clock-background) python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        clock-reference|clock-layout|clock-accessibility) python3 -B mobile/qa/android-clock.py "$out/clock" --check "${check#clock-}" || status=1 ;;
        clock-expired) SARBATO_M031_CAPTURE="$out/external/android.png" python3 -B mobile/qa/android-magic-expired.py --consume "${SARBATO_M031_FILE:?}" || status=1 ;;
        sent-reference|sent-layout|sent-accessibility) python3 -B mobile/qa/android-magic-sent.py "$out/sent" --check "${check#sent-}" || status=1 ;;
        magic-confirm) python3 -B mobile/qa/android-magic-confirm.py "$out/confirm" || status=1 ;;
        magic-paste|magic-resend|magic-exchange|magic-invalid|magic-remember|magic-offline|magic-busy|magic-done) python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        magic-reference|magic-layout|magic-accessibility|magic-ime) python3 -B mobile/qa/android-magic.py "$out/magic" --check "${check#magic-}" || status=1 ;;
        magic-errors) python3 -B mobile/qa/android-magic-errors.py "$out/magic" || status=1 ;;
        magic-limit|magic-pending|magic-recreate|magic-flag) python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        login-reference) python3 -B mobile/qa/android-login.py "$out/login" || status=1 ;;
        login-visual) python3 -B mobile/qa/android-login-visual.py "$out/login" || status=1 ;;
        keyboard-reference) python3 -B mobile/qa/android-login-keyboard.py "$out/keyboard" || status=1 ;;
        keyboard-profiles) python3 -B mobile/qa/android-login-keyboard-profiles.py "$out/keyboard" || status=1 ;;
        keyboard-submit) python3 -B mobile/qa/android-login-keyboard-submit.py || status=1 ;;
        keyboard-rotation) python3 -B mobile/qa/android-login-keyboard-rotation.py || status=1 ;;
        keyboard-email) python3 -B mobile/qa/android-login-keyboard-errors.py "$out/keyboard" --email-only || status=1 ;;
        keyboard-errors|keyboard-accessibility) python3 -B "mobile/qa/android-login-$check.py" "$out/keyboard" || status=1 ;;
        login-layout|login-accessibility|login-ime) python3 -B mobile/qa/android-login-layout.py "$out/login" --check "${check#login-}" || status=1 ;;
        login-actions|login-disabled|login-requests|login-recovery|login-workspace|login-revalidate|login-membership|login-background|login-intents)
            python3 -B "mobile/qa/android-$check.py" || status=1 ;;
        login-errors) python3 -B mobile/qa/android-login-errors.py "$out/errors" || status=1 ;;
        new-account) python3 -B mobile/qa/android-new-account.py "$out/new-account" || status=1 ;;
        invalid-baseline|invalid-reference|invalid-layout|invalid-accessibility|invalid-ime|invalid-all)
            python3 -B mobile/qa/android-invalid-code.py "$out/invalid" --check "${check#invalid-}" || status=1 ;;
        invalid-visual) python3 -B mobile/qa/android-invalid-visual.py "$out/invalid" || status=1 ;;
        invalid-actions|invalid-pending|invalid-limit|invalid-expired|invalid-lost)
            python3 -B "mobile/qa/android-${check}.py" || status=1 ;;
        incomplete-actions|incomplete-edit) python3 -B "mobile/qa/android-${check}.py" || status=1 ;;
        incomplete-baseline|incomplete-reference|incomplete-all|incomplete-layout|incomplete-accessibility|incomplete-ime)
            python3 -B mobile/qa/android-incomplete.py "$out/incomplete" --check "${check#incomplete-}" || status=1 ;;
        verify-link|verify-link-pending|verify-login|verify-recover|verify-limits|verify-interrupted) python3 -B "mobile/qa/android-verification-${check#verify-}.py" || status=1 ;;
        verify-link-layout) python3 -B mobile/qa/android-verification-link-layout.py "$out/verify-link-layout" || status=1 ;;
        verify-link-expired-before) python3 -B mobile/qa/android-verification-link-expired.py --baseline || status=1 ;;
        verify-link-expired) python3 -B mobile/qa/android-verification-link-expired.py || status=1 ;;
        verify-link-retry) python3 -B mobile/qa/android-verification-retry.py "$out/retry" || status=1 ;;
        verify-link-reopen) python3 -B mobile/qa/android-verification-reopen.py || status=1 ;;
        verify-link-retry-layout|verify-link-retry-accessibility)
            python3 -B "mobile/qa/android-verification-retry-${check##*-}.py" "$out/${check##*-}" || status=1 ;;
        verify-link-retry-limit) python3 -B mobile/qa/android-verification-retry-limit.py || status=1 ;;
        verify-resend) python3 -B mobile/qa/android-verification-resend.py || status=1 ;;
        account-size) python3 -B mobile/qa/android-account-size.py "$out/$check" || status=1 ;;
        account-form-size) python3 -B mobile/qa/android-account-size.py "$out/$check" form || status=1 ;;
        code) python3 -B mobile/qa/android-code.py "$out/code" || status=1 ;;
        code-limit) python3 -B mobile/qa/android-code-limit.py || status=1 ;;
        confirmed-before) python3 -B mobile/qa/confirmed_ui.py "$out/confirmed" --baseline || status=1 ;;
        confirmed) python3 -B mobile/qa/confirmed_ui.py "$out/confirmed" || status=1 ;;
        confirmed-actions|confirmed-edit|confirmed-recovery|confirmed-persistence|confirmed-switch|confirmed-pending|confirmed-revoked|confirmed-draft) python3 -B "mobile/qa/android-${check}.py" || status=1 ;;
        confirmed-compact) python3 -B mobile/qa/android-confirmed-compact.py "$out/confirmed" || status=1 ;;
        confirmed-all|confirmed-layout|confirmed-accessibility|confirmed-ime) python3 -B mobile/qa/android-confirmed-layout.py "$out/confirmed" --check "${check#confirmed-}" || status=1 ;;
        code-all|code-layout|code-actions|code-accessibility) python3 -B mobile/qa/android-code-layout.py "$out/code" --check "${check#code-}" || status=1 ;;
        verify-before) python3 -B mobile/qa/verification_ui.py "$out/verify" --baseline || status=1 ;;
        verify) python3 -B mobile/qa/verification_ui.py "$out/verify" || status=1 ;;
        verify-layout|verify-accessibility|verify-actions|verify-mail) python3 -B mobile/qa/android-verification-layout.py "$out/verify" --check "${check#verify-}" || status=1 ;;
        form) python3 -B mobile/qa/android-registration.py "$out" || status=1 ;;
        password-submit) python3 -B mobile/qa/android-password-submit.py || status=1 ;;
        password-compact) python3 -B mobile/qa/android-password-compact.py "$out/password" || status=1 ;;
        password) python3 -B mobile/qa/android-password.py "$out/password" || status=1 ;;
        password-layout|password-accessibility)
            python3 -B mobile/qa/android-password-layout.py "$out/password" --check "${check#password-}" || status=1 ;;
        roles|roles-layout|roles-accessibility|roles-compact|roles-tall|roles-landscape)
            mode=${check#roles}; mode=${mode:-form}
            python3 -B mobile/qa/android-registration-roles.py "$out/roles" --check "${mode#-}" || status=1 ;;
        intents-lock) python3 -B mobile/qa/android-registration-intents.py --verify-lock || status=1 ;;
        intents) python3 -B mobile/qa/android-registration-intents.py || status=1 ;;
        api)
            curl -fsS -o /dev/null http://127.0.0.1:4000/docs-json
            curl -fsS -o /dev/null http://127.0.0.1:8025/api/v1/info
            python3 -B mobile/qa/android-local.py || status=1 ;;
        rotation|errors|limit|privacy) python3 -B "mobile/qa/android-registration-$check.py" || status=1 ;;
        landscape) python3 -B mobile/qa/android-registration-layout.py "$out/layout" --profile landscape || status=1 ;;
        done) python3 -B mobile/qa/android-registration-ime.py "$out/ime" --done-only || status=1 ;;
        ime|layout|accessibility|links) python3 -B "mobile/qa/android-registration-$check.py" "$out/$check" || status=1 ;;
        *) echo "Test necunoscut — $check" >&2; exit 2 ;;
    esac
done
exit "$status"
