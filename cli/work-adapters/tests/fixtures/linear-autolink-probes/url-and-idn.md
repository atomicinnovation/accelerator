# URL, IDN and one-dot probe

#### U001 url-entity

x https://example.com/?a=1&amp;next=foo.io y

#### U002 url-entity

x https://example.com/?a=1&amp;next=foo\.io y

#### U003 url-entity

x https://example.com/?a=1&next=foo.io y

#### U004 url-entity

x https://example.com/&copy;/foo.io y

#### U005 url-entity

x https://example.com/&copy;/foo\.io y

#### U006 url-entity

x https://example.com/&lt;foo.io y

#### U007 url-entity

x https://example.com/&lt;foo\.io y

#### U008 url-entity

x https://example.com/?a=1&amp;b=foo.io&amp;c=bar.rs y

#### U009 url-markup

x https://example.com/**b**/foo.io y

#### U010 url-markup

x https://example.com/**b**/foo\.io y

#### U011 url-markup

x https://example.com/*b*foo.io y

#### U012 url-markup

x https://example.com/*b*foo\.io y

#### U013 url-markup

x https://example.com/`b`/foo.io y

#### U014 url-markup

x https://example.com/`b`/foo\.io y

#### U015 url-markup

x https://example.com/~~b~~/foo.io y

#### U016 url-markup

x https://example.com/~~b~~/foo\.io y

#### U017 url-markup

x https://example.com/<b>b</b>/foo.io y

#### U018 url-markup

x https://example.com/<b>b</b>/foo\.io y

#### U019 url-escape

x https://example.com/\_foo.io y

#### U020 url-escape

x https://example.com/\_foo\.io y

#### U021 url-escape

x https://example.com/\&foo.io y

#### I001 idn

x foo.рф y

#### I002 idn

x пример.рф y

#### I003 idn

x foo.РФ y

#### I004 idn

x foo.中国 y

#### I005 idn

x foo.भारत y

#### I006 idn

x foo.укр y

#### I007 idn

x foo.한국 y

#### I008 idn

x foo.みんな y

#### I009 idn

x foo.vermögensberatung y

#### I010 idn

x foo.ایران y

#### I011 idn

x foo.xn--p1ai y

#### I012 idn

x https://foo.рф y

#### I013 idn

x foo\.рф y

#### I014 idn

x foo.café y

#### D001 one-dot

x www.crates\.io y

#### D002 one-dot

x www\.crates.io y

#### D003 one-dot

x foo.io\.com y

#### D004 one-dot

x foo\.io.com y

#### D005 one-dot

x a.rs\.b.io y

#### D006 one-dot

x a.io.b\.io y

#### D007 one-dot

x a\.b.c.io y

#### D008 one-dot

x a.b\.c.io y

#### D009 one-dot

x foo.rs\.io:80 y

#### D010 one-dot

x foo\.rs.io:80 y

#### D011 one-dot

x foo.io.md y

#### D012 one-dot

x foo.io\.md y

#### D013 one-dot

x foo.io.toml y

#### D014 one-dot

x foo.io\.toml y

#### D015 one-dot

x foo\.io.toml y

#### D016 one-dot-email

x a@1.2.3\.4 y

#### D017 one-dot-email

x a@1\.2.3.4 y

#### D018 one-dot-email

x a@b.c\.io y

#### D019 one-dot-email

x a@b\.c.io y

#### D020 one-dot-email

x a@b.io\.com y
