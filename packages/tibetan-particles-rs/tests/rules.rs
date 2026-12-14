//! Ports of the Python suite (tibetan-particles/tests): same sentences, same expectations.
use tibetan_particles::{fix_genitive_particles, genitive_edits, has_botok, Error, AGENTIVE, GENITIVE, SAFE_WHITELIST};

/// Modes to run each case in: regex always, botok-rs when its dictionary is available.
fn modes() -> Vec<Option<bool>> {
    if has_botok() { vec![Some(false), Some(true)] } else { vec![Some(false)] }
}

const FIXES: [(&str, &str); 9] = [
    ("དཔེ་དེབ་དེའི་ནང་གི་ཡིག་གྱི་ནང་ནས་གནད་དོན་གལ་ཆེན་མང་པོ་མཐོང་རྒྱུ་འདུག",
     "དཔེ་དེབ་དེའི་ནང་གི་ཡིག་གི་ནང་ནས་གནད་དོན་གལ་ཆེན་མང་པོ་མཐོང་རྒྱུ་འདུག"),
    ("དགུན་ཁའི་དུས་སུ་ཁང་ཀྱི་ནང་ནས་མེ་ཐབ་ཀྱི་དྲོད་ཁང་སོས་པ་ཞིག་ཚོར་བྱུང་།",
     "དགུན་ཁའི་དུས་སུ་ཁང་གི་ནང་ནས་མེ་ཐབ་ཀྱི་དྲོད་ཁང་སོས་པ་ཞིག་ཚོར་བྱུང་།"),
    ("ལྷ་སའི་ཕོ་བྲང་གྱི་ནང་ནས་ལོ་རྒྱུས་ཀྱི་ཡིག་ཆ་རྩ་ཆེན་མང་པོ་ཉར་ཚགས་བྱས་ཡོད།",
     "ལྷ་སའི་ཕོ་བྲང་གི་ནང་ནས་ལོ་རྒྱུས་ཀྱི་ཡིག་ཆ་རྩ་ཆེན་མང་པོ་ཉར་ཚགས་བྱས་ཡོད།"),
    ("སེམས་ཅན་ཐམས་ཅད་གི་དོན་དུ་བྱང་ཆུབ་ཀྱི་སེམས་བསྐྱེད་པ་ནི་ཧ་ཅང་རླབས་ཆེན་ཡིན།",
     "སེམས་ཅན་ཐམས་ཅད་ཀྱི་དོན་དུ་བྱང་ཆུབ་ཀྱི་སེམས་བསྐྱེད་པ་ནི་ཧ་ཅང་རླབས་ཆེན་ཡིན།"),
    ("ནང་པའི་ཆོས་གྱི་སྒོ་ཡིན་ན་བྱམས་པ་དང་སྙིང་རྗེ་ལ་གཙོ་བོར་འཛིན་དགོས།",
     "ནང་པའི་ཆོས་ཀྱི་སྒོ་ཡིན་ན་བྱམས་པ་དང་སྙིང་རྗེ་ལ་གཙོ་བོར་འཛིན་དགོས།"),
    ("ས་གནས་དེའི་ཡུལ་ཀྱི་མི་མང་རྣམས་ཀྱིས་སྟོན་ཐོག་བསྡུ་བའི་དུས་སྟོན་ལ་དགའ་སྟོན་བྱས།",
     "ས་གནས་དེའི་ཡུལ་གྱི་མི་མང་རྣམས་ཀྱིས་སྟོན་ཐོག་བསྡུ་བའི་དུས་སྟོན་ལ་དགའ་སྟོན་བྱས།"),
    ("དབང་པོ་གཟུགས་ཅན་གྱི་ནང་ནས་མིག་གྱི་ཤེས་པ་ཡིན་ན་གཟུགས་ཀྱི་རྣམ་པ་འཛིན་པ་ཡིན།",
     "དབང་པོ་གཟུགས་ཅན་གྱི་ནང་ནས་མིག་གི་ཤེས་པ་ཡིན་ན་གཟུགས་ཀྱི་རྣམ་པ་འཛིན་པ་ཡིན།"),
    ("ཁྱིམ་ཀྱིས་ལས་ཀ་བྱས་པའི་འབྲས་བུར་ནང་མི་ཚང་མ་བདེ་སྐྱིད་ལྡན་པར་གནས།",
     "ཁྱིམ་གྱིས་ལས་ཀ་བྱས་པའི་འབྲས་བུར་ནང་མི་ཚང་མ་བདེ་སྐྱིད་ལྡན་པར་གནས།"),
    ("སྨན་པ་དེས་སྲོལ་རྒྱུན་གྱི་ཆིང་གི་རིགས་དང་ཆིང་གྱིས་བཟོས་པའི་སྨན་རྫས་རྣམས་ངོ་སྤྲོད་བྱས།",
     "སྨན་པ་དེས་སྲོལ་རྒྱུན་གྱི་ཆིང་གི་རིགས་དང་ཆིང་གིས་བཟོས་པའི་སྨན་རྫས་རྣམས་ངོ་སྤྲོད་བྱས།"),
];

const CLEAN: [&str; 8] = [
    "ཤིན་ཏུ་ཡག་པོ་དང་ཀུན་ཏུ་བཟང་པོ།",
    "རྟག་ཏུ་རབ་ཏུ་ཡོངས་སུ་མངོན་སུམ།",
    "མིག་གི་ཤེས་པ་ཡིན།",
    "ཁྱིམ་གྱིས་ལས་ཀ་བྱས།",
    "ཡུལ་དུ་ཕྱིན།",
    "ཁྱིམ་ལ་སོང་།",
    "ང་ཀྱི་ཡུལ་དུ་མ་གྱི།",
    "ཁང་པར་འགྲོ།",
];

/// (label, input, expected output); expected == input means "must pass untouched".
const TRAPS: [(&str, &str, Option<&str>); 12] = [
    ("1 whitelist ཤིན་ཏུ, agentive ཀྱིས after ས", "སློབ་མ་རྣམས་ཀྱིས་དཔེ་དེབ་དེ་ཤིན་ཏུ་ལེགས་པར་བཀླགས་ནས་གནད་དོན་རྣམས་ངེས་པར་བྱས།", None),
    ("2 agentive གིས after ང, compound དམིགས་བསྟན", "ཁོང་གིས་དམིགས་བསྟན་ལས་ཀ་བྱས།", None),
    ("3 auxiliary བྱེད་ཀྱི་ཡོད", "ཁོ་རང་ཚོས་དེ་རིང་ལས་ཀ་བྱེད་ཀྱི་ཡོད།", None),
    ("4 negation མ་ and ཡི་གེ", "ཁོང་གིས་ཡི་གེ་དེ་མ་བྲིས་པར་སྔ་དྲོ་སློབ་གྲྭར་སོང་སྟེ་དགེ་རྒན་ལ་ཐུག་འཕྲད་བྱས།", None),
    ("5 genitive ཀྱི after ད", "བོད་ཀྱི་རིག་གཞུང་དང་སྤྱི་ཚོགས་ཀྱི་གནས་ཚུལ་ནི་ཧ་ཅང་ཕྱུག་པོ་དང་སྣ་མང་ཡོད།", None),
    ("6 agentive ཀྱིས after ས", "བཀྲ་ཤིས་ཀྱིས་དེབ་དེ་ཀློག་བཞིན་འདུག", None),
    ("7 agentive གྱིས after ར", "དཔའ་བོའི་དཔའ་ངར་གྱིས་དགྲ་བོ་ཕམ་པར་བྱས་ཏེ་ཡུལ་མི་རྣམས་ལ་ཞི་བདེ་བསྐྲུན།", None),
    ("8 words that merely contain particle-like pieces", "ཆོས་རྒྱུད་འཛིན་མཁན་ཚོས་གཙུག་ལག་ཁང་དུ་མཆོད་འབུལ་བྱས།", None),
    ("9 MISMATCH བོད་གྱི", "བོད་གྱི་སྐད་ཡིག་འདི་ཉམས་གསོ་བྱེད་དགོས།", Some("བོད་ཀྱི་སྐད་ཡིག་འདི་ཉམས་གསོ་བྱེད་དགོས།")),
    ("10 MISMATCH ཁོང་གྱིས", "ཁོང་གྱིས་ཡི་གེ་དེ་བྲིས་སོང་།", Some("ཁོང་གིས་ཡི་གེ་དེ་བྲིས་སོང་།")),
    ("10b MISMATCH ཁོང་ཀྱིས", "ཁོང་ཀྱིས་ཡི་གེ་དེ་བྲིས་སོང་།", Some("ཁོང་གིས་ཡི་གེ་དེ་བྲིས་སོང་།")),
    ("10c stray space before the tsheg", "ཁོང་གིས ་ཡི་གེ་དེ་བྲིས་སོང་།", None),
];

fn fix(text: &str, m: Option<bool>) -> String {
    fix_genitive_particles(text, m).unwrap()
}

#[test]
fn wrong_forms_are_swapped() {
    for m in modes() {
        for (wrong, expected) in FIXES {
            assert_eq!(fix(wrong, m), expected, "{m:?} {wrong}");
        }
    }
}

#[test]
fn clean_text_is_unchanged() {
    for m in modes() {
        for t in CLEAN {
            assert_eq!(fix(t, m), t, "{m:?} {t}");
        }
    }
}

#[test]
fn already_correct_forms_are_not_flagged() {
    for m in modes() {
        for (_, expected) in FIXES {
            assert!(genitive_edits(expected, m).unwrap().is_empty(), "{m:?} {expected}");
        }
    }
}

#[test]
fn mismatches_are_flagged_with_exact_character_offsets() {
    for m in modes() {
        for (wrong, expected) in FIXES {
            let edits = genitive_edits(wrong, m).unwrap();
            assert_eq!(edits.len(), 1, "{m:?} {wrong}");
            let e = &edits[0];
            let chars: Vec<char> = wrong.chars().collect();
            let found: String = chars[e.start..e.end].iter().collect();
            assert_eq!(found, e.found);
            assert_ne!(e.found, e.expected);
            let rebuilt: String = chars[..e.start].iter().collect::<String>() + &e.expected + &chars[e.end..].iter().collect::<String>();
            assert_eq!(rebuilt, expected);
        }
    }
}

#[test]
fn traps() {
    for m in modes() {
        for (label, text, expected) in TRAPS {
            assert_eq!(fix(text, m), expected.unwrap_or(text), "{m:?} {label}");
        }
    }
}

#[test]
fn whitelist_words_and_touching_particles_are_untouched() {
    for m in modes() {
        for w in SAFE_WHITELIST {
            let t = format!("བྱ་{w}་བཟང་།");
            assert_eq!(fix(&t, m), t, "{m:?} {w}");
        }
        let t = "མངོན་སུམ་གི་ཤེས་པ།";
        assert_eq!(fix(t, m), t);
    }
}

#[test]
fn replacement_only_never_inserts_or_deletes() {
    let all: Vec<&str> = FIXES.iter().map(|f| f.0).chain(CLEAN).collect();
    for m in modes() {
        for t in &all {
            let out = fix(t, m);
            let (a, b): (Vec<&str>, Vec<&str>) = (t.split('་').collect(), out.split('་').collect());
            assert_eq!(a.len(), b.len(), "{m:?} {t}");
            for (x, y) in a.iter().zip(&b) {
                if x != y {
                    let (x, y) = (x.split('།').next().unwrap(), y.split('།').next().unwrap());
                    assert!(GENITIVE.contains(&x) || AGENTIVE.contains(&x));
                    assert!(GENITIVE.contains(&y) || AGENTIVE.contains(&y));
                }
            }
        }
    }
}

#[test]
fn missing_particle_is_never_inserted() {
    for m in modes() {
        for t in ["ཁང་ནང་ན།", "ཡིག་ཚང་ཡིན།", "མིག་ཤེས་པ་ཡིན།"] {
            assert_eq!(fix(t, m), t);
        }
    }
}

#[test]
fn shad_or_space_before_the_particle_blocks_the_swap() {
    for m in modes() {
        for t in ["ཡིག། གྱི་ནང་ན།", "ཡིག་ གྱི་ནང་ན།"] {
            assert_eq!(fix(t, m), t, "{m:?} {t}");
        }
    }
}

#[test]
fn empty_and_non_tibetan_text() {
    for m in modes() {
        for t in ["", "abc 123", "།།"] {
            assert_eq!(fix(t, m), t);
        }
    }
}

#[test]
fn particle_chains_are_left_alone_by_botok() {
    if !has_botok() {
        return;
    }
    let t = "ཅི་ནས་ཀྱང་གྱིས་ཞེས་བྱ།";
    assert_eq!(fix(t, Some(true)), t);
}

#[test]
fn requiring_botok_without_it_is_an_error_not_a_silent_fallback() {
    if has_botok() {
        return; // only meaningful when the dictionary is unavailable
    }
    assert_eq!(fix_genitive_particles("ཡིག་གྱི་ནང་ན།", Some(true)), Err(Error::BotokUnavailable));
}
