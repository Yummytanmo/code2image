"""Original, fixed SVG inputs to the SketchDirector compositor for GenEval++ #41."""


def clock(i):
    hue = ("#29968b", "#ed8262", "#5488bc")[i]
    a,b = [(300,60), (30,180), (225,330)][i]
    ticks = "".join(f'<path d="M72 20v{7 if k%3==0 else 4}" transform="rotate({30*k} 72 72)"/>' for k in range(12))
    return f"""<g stroke="#1c3045" stroke-width="2" stroke-linecap="round">
    <circle cx="72" cy="72" r="68" fill="{hue}"/>
    <circle cx="72" cy="72" r="58" fill="#fffaf0"/>
    {ticks}
    <path fill="#1c3045" d="M69 76L71 42Q72 39 73 42L75 76Z" transform="rotate({a} 72 72)"/>
    <path fill="#1c3045" d="M70 75L72 32L74 75Z" transform="rotate({b} 72 72)"/>
    <circle cx="72" cy="72" r="5" fill="{hue}"/>
    </g>"""


cat = """<g stroke="#273349" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="#eda655">
<path d="M131 239C221 258 238 171 190 159C172 153 171 177 186 180C206 185 198 229 142 215Z"/>
<path d="M177 169C176 187 204 170 195 162Q185 156 181 161Z" fill="#fff1d3" stroke="none"/>
<path d="M48 126C30 146 51 164 37 193Q18 232 42 245C68 255 137 252 153 243C189 224 155 175 131 115Z"/>
<path d="M59 135Q34 201 67 244L130 244Q143 189 108 134" fill="#fff1d3" stroke="none"/>
<path d="M59 176L62 226Q45 231 50 244Q54 252 77 247Q87 245 84 229L87 197
 M101 196L102 229Q89 236 94 245Q100 253 124 246Q132 243 128 228L131 184" fill="#fff1d3"/>
<path d="M59 241L58 247M68 242L67 248M104 241L104 247M114 241L113 247"/>
<path d="M140 160L155 165L149 178Z M150 184L165 192L157 203Z" fill="#b75835" stroke="none"/>
<path d="M19 19Q18 4 29 11L70 40Q95 34 118 41L160 12Q173 3 170 22L164 77C198 162 4 178 17 84L23 69Z"/>
<path d="M30 29L57 48L32 61Z M159 30L132 48L155 61Z" fill="#f78377" stroke="none"/>
<path d="M73 40L82 62L86 38M91 38L98 67L106 39M110 40L115 59L122 40" fill="#b75835" stroke="none"/>
<path d="M49 124Q41 98 72 97Q94 82 111 97Q142 98 135 122Q95 160 49 124Z" fill="#fff1d3" stroke="none"/>
<g fill="#273349">
<ellipse cx="62" cy="86" rx="6" ry="9"/><ellipse cx="123" cy="86" rx="6" ry="9"/>
<circle cx="63" cy="83" r="2" fill="white" stroke="none"/><circle cx="124" cy="83" r="2" fill="white" stroke="none"/>
<path d="M86 99Q92 97 99 99L92 105Z"/>
</g>
<path d="M92 105Q89 119 80 111M92 105Q96 118 105 111
 M49 106L5 101M48 113L8 119M136 106L181 101M136 113L179 120" fill="none"/>
<path d="M48 137Q93 160 137 136L137 146Q93 168 48 147Z" fill="#369c95"/>
<circle cx="94" cy="158" r="9" fill="#ffd06a"/>
<path d="M94 160V166"/>
</g>"""
