if exists("b:current_syntax") | finish | endif
syn keyword nashKeyword var let const type enum tuple object case of if elif else while for in notin proc iterator func converter template return yield break continue discard echo block nil defer try except finally raise import from include export and or not div mod xor shl shr ashr true false
syn match nashComment "#.*$"
syn region nashString start=+"+ skip=+\\.+ end=+"+ oneline
syn region nashString start=+'+ skip=+\\.+ end=+'+ oneline
syn region nashString start=+"""+ end=+"""+
syn match nashNumber "\<\d[0-9_]*\(\.\d\+\)\?\>"
hi def link nashKeyword Keyword
hi def link nashComment Comment
hi def link nashString String
hi def link nashNumber Number
let b:current_syntax = "nash"
