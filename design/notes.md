# The old banknotes on the counter

During a call the hall's counter shows old money: dollars for the sum, and a note of the country it goes to. Each picture is marked public
domain on its page on Wikimedia Commons. They were laid on the marble in the hall's 3D scene and cut out there, so the files in
`frontend/src/hall/pictures/notes/` are small and slanted, once in the shade and once in the sun.

A free picture doesn't settle whether money may be shown. So the page keeps to the strictest rules found, those of the
[United States](https://www.law.cornell.edu/cfr/text/31/411.1) and of the central banks:

- only old notes, never one that is in use today;
- one side of a note, and always small: `LONGEST` in `frontend/src/hall/crop.ts` keeps every note under three quarters of its real size;
- nothing of ours printed on a note, and nothing changed in it;
- beside them stands "Simulated money. Historic notes, shown for the currency, not their value."

A country without a note that is clearly allowed gets a banker's draft with the sum on it: our own drawing, and beside it stands "made up".

When a caller changes foreign money, the same old notes lie there for its currency (`HOMES` in `frontend/src/currencies/money.ts`): a French one for the euro, and a banker's draft for the shekel and the Mexican peso. On the left
of the counter it's the same picture, laid along the marble, and nothing in it is changed. Beside each stands what it is, such as "Old note: 1,000 francs, 1926".

When a caller has sold gold or silver, dollar notes lie folded once in the pan of the balance (`wad-…` in `frontend/src/metals/pictures/`). They were laid flat from the pictures of the same notes, printed on one side, and are
shown at 72% of their size against the metal.

| File | Country | Note | Year | Who made the scan | Source |
| --- | --- | --- | --- | --- | --- |
| usd-1000-1890-back | United States | 1,000 dollars, Treasury Note | 1890 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$1000-TN-1890-Fr-379a.jpg) |
| usd-500-1869-back | United States | 500 dollars, Legal Tender Note | 1869 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$500-LT-1869-Fr-184.jpg) |
| usd-100-1890-back | United States | 100 dollars, Treasury Note | 1890 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$100-TN-1890-Fr-377.jpg) |
| usd-50-1918-back | United States | 50 dollars, Federal Reserve Bank Note, St. Louis | 1918 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$50-FRBN-1918-Fr.831.jpg) |
| usd-20-1890-back | United States | 20 dollars, Treasury Note | 1890 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$20-TN-1890-Fr-374.jpg) |
| usd-10-1890-back | United States | 10 dollars, Treasury Note | 1890 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$10-TN-1890-Fr-367.jpg) |
| usd-1-1890-back | United States | 1 dollar, Treasury Note | 1890 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:US-$1-TN-1890-Fr-347.jpg) |
| ars-200pesos-1895-front | Argentina | 200 pesos moneda nacional | 1895 | Commons user EmBOTellado, own scan | [Commons](https://commons.wikimedia.org/wiki/File:Argentina-1895-Bill-200-Obverse.png) |
| aud-1pound-1918-back | Australia | 1 pound, Commonwealth of Australia | 1918 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:AUS-4d-Commonwealth_of_Australia-One_Pound_(1918).jpg) |
| brl-1000milreis-1923-back | Brazil | 1,000 mil-réis, Banco do Brasil, printer's model (MODELO, number 000000) | 1923 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:BRA-123-Banco_do_Brasil-1000_Mil_Reis_(1923).jpg) |
| cad-5dollars-1859-front | Canada | 5 dollars, Colonial Bank of Canada (private bank), Toronto | 1859 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:CAN-S1670-Colonial_Bank_of_Canada,_Toronto-5_Dollars_(1859).jpg) |
| cop-100-1900-front | Colombia | 100 pesos, Banco de Oriente (private bank), Rionegro | 1900 | an eBay seller (bisco5); put on Commons by user Donald Trung | [Commons](https://commons.wikimedia.org/wiki/File:100_Pesos_-_Banco_De_Oriente_(1900)_Bisco5_01.jpg) |
| eur-france-1000francs-1926-front | France (euro) | 1,000 francs | 1926 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:FRA-67j-Banque_de_France-1000_France_(1926).jpg) |
| eur-germany-100mark-1920-back | Germany (euro) | 100 mark, Reichsbanknote | 1920 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:GER-69b-Reichsbanknote-100_Mark_(1920).jpg) |
| inr-10rupees-1910-front | India | 10 rupees, Government of India | 1910 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:IND-A10a-Government_of_India-10_Rupees_(1910).jpg) |
| idr-100rupiah-1947-back | Indonesia | 100 rupiah, Republik Indonesia | 1947 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:IND-24-Republik_Indonesia-100_Rupiah_(1947).jpg) |
| jpy-100mon-1868-front | Japan | 100 copper mon, Amagasaki | 1868-69 | the American Numismatic Society, 1937.179.31299 | [Commons](https://commons.wikimedia.org/wiki/File:Paper_100_copper_mon_of_Empire_of_Japan,_Amagasaki._1937.179.31299_(Obverse).jpg) |
| php-1peso-1924-front | Philippines | 1 peso, Treasury Certificate | 1924 | Commons user Godot13, from the Smithsonian's National Museum of American History collection | [Commons](https://commons.wikimedia.org/wiki/File:PHI-68c-Philippine_Islands-Treasury_Certificate-1_Peso_(1924).jpg) |
| pln-100zlotych-1932-front | Poland | 100 zlotych, Bank Polski | 1932 | the Museum of the National Bank of the Republic of Belarus; put on Commons by user Vitaly Zdanevich. Design: Józef Mehoffer | [Commons](https://commons.wikimedia.org/wiki/File:КП347-14-2-Банкнота_100_злотых_1932_front.jpg) |
| chf-100-2nd-series-front | Switzerland | 100 francs, 2nd series | this one signed 1947 | the Swiss National Bank, which gave Commons the picture | [Commons](https://commons.wikimedia.org/wiki/File:CHF100_2_front_horizontal.jpg) |
| uah-100hryvnia-1918-front | Ukraine | 100 hryvnia, People's Republic | 1918 | a scan put on Commons by user Transcan; the page doesn't name the maker outright. Design: Heorhii Narbut | [Commons](https://commons.wikimedia.org/wiki/File:Ukrainian_100_hryvnia's_note_of_the_People's_repub.jlic_of_Ukraine_(1918)_front_side.jpg) |
| gbp-20pounds-1838-front | United Kingdom | 20 pounds, Bank of England, old white note | 1838 | the Bank of England, from its page on withdrawn notes | [Commons](https://commons.wikimedia.org/wiki/File:20_BoE_issue_I456A.jpg) |

## The other things on the counter

The cash register is our own design, after the look of brass registers of about 1900 to 1910, with no maker's name on it. The map on the globe is
drawn from [Natural Earth](https://www.naturalearthdata.com/), which is in the public domain, without names and with all borders alike. One thing differs from
its default: Crimea belongs to Ukraine, as in United Nations General Assembly resolution 68/262.
