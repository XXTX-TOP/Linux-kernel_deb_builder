# Test key files contain the URL selected by the downloader's curl fixture.
case " $* " in
    *" --show-keys "*)
        for file do :; done
        case "$(cat "$file")" in
            *pf113mfnx1f3eb1yiwhsipa91xfc7o4x) fingerprint=ABAF11C65A2970B130ABE3C479BE3E4300411886 ;;
            *e3n9xnm94c5apezqnj1pmrfuaoyfm8cf) fingerprint=647F28654894E3BD457199BE38DBBDC86092693E ;;
            *7j1cnb5wfkj3ts7cgy4xz1gwsz9xs5mj) fingerprint=E27E5D8A3403A2EF66873BBCDEA66FF797772CDC ;;
            *search=0x*) fingerprint=$(sed 's/.*search=0x//' "$file") ;;
            *) exit 2 ;;
        esac
        printf 'pub::::::::::\nfpr:::::::::%s:\n' "${TEST_KEY_FINGERPRINT:-$fingerprint}"
        ;;
    *" --verify "*) echo "$SIGNATURE_STATUS"; exit "${GPG_EXIT:-0}" ;;
esac
