import type { CSSProperties, ReactNode } from 'react';
import { AbsoluteFill, Audio, Easing, OffthreadVideo, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { loadFont } from '@remotion/google-fonts/RozhaOne';
import timeline from './timeline.json';
import whisper from '../public/voice/voices.json';

const { fontFamily: DISPLAY } = loadFont('normal', { subsets: ['latin', 'devanagari'], weights: ['400'] });
const SCRIPTS = `"${DISPLAY}","Noto Serif Bengali","Noto Serif Tamil","Noto Serif Telugu","Noto Serif Gujarati","Noto Serif Kannada","Noto Serif Malayalam","Noto Sans Malayalam","Noto Serif Gurmukhi","Noto Serif Oriya",serif`;
const TEXT = '"Noto Sans","Noto Sans Devanagari","Noto Sans Gurmukhi","Noto Sans Kannada",sans-serif';
const C = { night: '#070a1c', ink: '#f6efe0', lamp: '#f4b04a', whisper: '#7fd0e6', shout: '#ff8a66', sound: '#e3a0e0' }; // the game's own colours
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const out = Easing.out(Easing.cubic);

/** A piece of gameplay. punch: the picture jumps on the cut. */
const Shot = ({ name, from = 0, punch = 0, dim = 0, blur = 0 }: { name: string; from?: number; punch?: number; dim?: number; blur?: number }) => {
  const f = useCurrentFrame(), scale = 1.01 + punch * interpolate(f, [0, 12], [1, 0], { ...clamp, easing: out });
  return (
    <AbsoluteFill style={{ background: C.night, overflow: 'hidden' }}>
      <OffthreadVideo muted src={staticFile(`shots/${name}.mp4`)} startFrom={from} style={{ width: '100%', height: '100%', transform: `scale(${scale})`, filter: blur ? `blur(${blur}px)` : undefined }} />
      <AbsoluteFill style={{ background: 'radial-gradient(ellipse at center, transparent 52%, rgba(4,6,20,.72) 100%)' }} />
      {dim > 0 && <AbsoluteFill style={{ background: C.night, opacity: dim }} />}
    </AbsoluteFill>
  );
};

/** One line of story, low on the left. */
const Line = ({ children, at = 6, style }: { children: ReactNode; at?: number; style?: CSSProperties }) => {
  const f = useCurrentFrame() - at;
  return (
    <AbsoluteFill style={{ background: 'linear-gradient(transparent 58%, rgba(5,8,26,.88))' }}>
      <div style={{ position: 'absolute', left: 120, bottom: 104, font: `92px/1.08 ${SCRIPTS}`, color: C.ink, opacity: interpolate(f, [0, 10], [0, 1], clamp), transform: `translateY(${interpolate(f, [0, 16], [26, 0], { ...clamp, easing: out })}px)`, ...style }}>{children}</div>
    </AbsoluteFill>
  );
};

/** The way Mithu speaks, in the language he speaks it, with what he says. */
const Way = ({ word, english, color, says, loud = false }: { word: string; english: string; color: string; says: string; loud?: boolean }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig(), s = spring({ frame: f, fps, config: { damping: loud ? 9 : 16, stiffness: 190 } }), shake = loud ? Math.sin(f * 2.4) * 7 * Math.exp(-f / 9) : 0;
  return (
    <AbsoluteFill style={{ background: 'linear-gradient(transparent 50%, rgba(5,8,26,.92))' }}>
      <div style={{ position: 'absolute', left: 110, right: 110, bottom: 84, display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between', gap: 60, transform: `translateX(${shake}px)` }}>
        <div style={{ transform: `scale(${interpolate(s, [0, 1], [loud ? 1.5 : 0.92, 1])})`, transformOrigin: 'left bottom', opacity: Math.min(1, f / 3) }}>
          <div style={{ font: `650 34px ${TEXT}`, color: C.ink, marginBottom: 4 }}>{english}</div>
          <div style={{ font: `900 ${loud ? 170 : 140}px/1.22 ${SCRIPTS}`, color, whiteSpace: 'nowrap' }}>{word}</div>
        </div>
        <div style={{ font: `500 38px/1.35 ${TEXT}`, color: C.ink, textAlign: 'right', maxWidth: 720, paddingBottom: 26, opacity: interpolate(f, [6, 14], [0, 1], clamp) }}>“{says}”</div>
      </div>
    </AbsoluteFill>
  );
};

const Flash = ({ color = '#fff4dc', power = 0.8 }) => <AbsoluteFill style={{ background: color, opacity: interpolate(useCurrentFrame(), [0, 7], [power, 0], clamp) }} />;

/** The dark at the start: only a whisper, drawn from the loudness of the real clip. */
const Dark = () => {
  const f = useCurrentFrame(), t = (f - 18) / 30, levels = whisper['sleeping-hindi'].moments.map((m) => m.level), n = 71;
  return (
    <AbsoluteFill style={{ background: C.night, alignItems: 'center', justifyContent: 'center', opacity: interpolate(f, [82, 90], [1, 0], clamp) }}>
      <div style={{ display: 'flex', gap: 9, alignItems: 'center', height: 260 }}>
        {Array.from({ length: n }, (_, i) => {
          const away = Math.abs(i - (n - 1) / 2), k = (t - away * 0.012) / 0.05, a = levels[Math.floor(k)] ?? 0, b = levels[Math.ceil(k)] ?? 0, level = k < 0 ? 0 : a + (b - a) * (k % 1);
          const h = 4 + level * 300 * Math.exp(-((away / 21) ** 2)) * (0.45 + 0.55 * Math.abs(Math.sin(i * 1.9 + t * 7)));
          return <div key={i} style={{ width: 5, height: h, borderRadius: 3, background: C.whisper, opacity: interpolate(f, [2, 16], [0, 1], clamp) * (1 - away / n) }} />;
        })}
      </div>
      <div style={{ font: `italic 500 42px ${TEXT}`, color: C.ink, marginTop: 26, opacity: interpolate(f, [26, 40], [0, 0.92], clamp) }}>“Meera, take the left door.”</div>
    </AbsoluteFill>
  );
};

/** The choice the player makes. The pointer looks at two of them and presses the third. */
const Choice = () => {
  const f = useCurrentFrame(), { fps } = useVideoConfig(), on = f < 11 ? 0 : f < 25 ? 1 : 2, press = f >= 44;
  const x = interpolate(f, [0, 8, 14, 22, 29, 38], [610, 610, 960, 960, 1310, 1310], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  return (
    <AbsoluteFill style={{ background: 'rgba(6,9,28,.62)', alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ font: `80px ${SCRIPTS}`, color: C.ink, marginBottom: 52, opacity: interpolate(f, [0, 7], [0, 1], clamp) }}>How should he say it?</div>
      <div style={{ display: 'flex', gap: 30 }}>
        {([['Whisper', C.whisper], ['Normal voice', C.lamp], ['Shout', C.shout]] as const).map(([label, c], i) => {
          const s = spring({ frame: f - i * 2, fps, config: { damping: 15, stiffness: 200 } }), hit = press && i === 2, hot = on === i;
          return <div key={label} style={{ width: 320, height: 132, display: 'grid', placeItems: 'center', borderRadius: 14, border: `3px solid ${hot ? c : '#3a4678'}`, background: hit ? c : '#0b1130', color: hit ? C.night : c, font: `700 42px ${TEXT}`, opacity: s * (press && i < 2 ? 0.35 : 1), transform: `translateY(${(1 - s) * 40}px) scale(${hit ? 1.08 : hot ? 1.03 : 1})` }}>{label}</div>;
        })}
      </div>
      <svg width="64" height="64" viewBox="0 0 24 24" style={{ position: 'absolute', left: x + 40, top: 640, transform: `scale(${press ? 0.85 : 1})` }}><path d="M4 2l15 11-7 1 4 7-3 1.500-4-7-5 5z" fill={C.ink} stroke={C.night} strokeWidth="1.300" /></svg>
    </AbsoluteFill>
  );
};

/** The idea, in two lines and nothing more. */
const Statement = () => {
  const f = useCurrentFrame(), a = interpolate(f, [0, 8], [0, 1], clamp), b = f - 65;
  return (
    <AbsoluteFill style={{ background: C.night, alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
      <div style={{ transform: `scale(${1 + f * 0.0004})` }}>
        <div style={{ font: `92px/1.2 ${SCRIPTS}`, color: C.ink, opacity: a * interpolate(b, [0, 10], [1, 0.42], clamp) }}>Most AI voices take a test.</div>
        <div style={{ font: `132px/1.25 ${SCRIPTS}`, color: C.lamp, opacity: interpolate(b, [0, 5], [0, 1], clamp), transform: `scale(${interpolate(b, [0, 14], [1.12, 1], { ...clamp, easing: out })})` }}>This one pulls off a heist.</div>
      </div>
    </AbsoluteFill>
  );
};

/** The same whispered name in eleven languages, one on every beat. */
const Roll = () => {
  const { langs, each } = timeline.roll, f = useCurrentFrame(), i = Math.min(langs.length - 1, Math.floor(f / each)), g = f - i * each, [, name, meera] = langs[i];
  return (
    <AbsoluteFill>
      {langs.map(([id, , , shot], k) => <Sequence key={id} from={k * each} durationInFrames={each}><Shot name={shot as string} from={k === 6 ? 125 : 24} punch={0.09} dim={0.5} /></Sequence>)}
      <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ font: `900 270px/1.35 ${SCRIPTS}`, color: C.ink, transform: `scale(${interpolate(g, [0, 5, 15], [1.14, 1, 0.985], { ...clamp, easing: out })})`, textShadow: '0 8px 60px rgba(4,6,20,.8)' }}>{meera}</div>
        <div style={{ font: `700 68px/1.4 ${SCRIPTS}`, color: C.lamp, textShadow: '0 2px 24px rgba(4,6,20,.9)' }}>{name}</div>
      </AbsoluteFill>
      <div style={{ position: 'absolute', left: 0, right: 0, bottom: 70, display: 'flex', justifyContent: 'center', gap: 16 }}>
        {langs.map(([id], k) => <div key={id} style={{ width: 54, height: 6, borderRadius: 3, background: k <= i ? C.lamp : 'rgba(246,239,224,.22)' }} />)}
      </div>
    </AbsoluteFill>
  );
};

const Card = ({ children }: { children: ReactNode }) => (
  <AbsoluteFill style={{ background: C.night, alignItems: 'center', justifyContent: 'center', font: `118px/1.2 ${SCRIPTS}`, color: C.ink, textAlign: 'center' }}>
    <div style={{ transform: `scale(${interpolate(useCurrentFrame(), [0, 45], [1.03, 1], { ...clamp, easing: out })})` }}>{children}</div>
  </AbsoluteFill>
);

const Title = () => {
  const f = useCurrentFrame(), { fps } = useVideoConfig(), s = spring({ frame: f, fps, config: { damping: 18, stiffness: 90 } });
  const show = (at: number): CSSProperties => ({ opacity: interpolate(f, [at, at + 14], [0, 1], clamp), transform: `translateY(${interpolate(f, [at, at + 18], [18, 0], { ...clamp, easing: out })}px)` });
  return (
    <AbsoluteFill>
      <Shot name="perch" />
      <AbsoluteFill style={{ background: 'linear-gradient(90deg, transparent 22%, rgba(6,9,28,.86) 56%)' }} />
      <div style={{ position: 'absolute', left: 860, right: 90, top: 0, bottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <div style={{ font: `232px/1 ${SCRIPTS}`, color: C.lamp, transform: `scale(${interpolate(s, [0, 1], [1.12, 1])})`, transformOrigin: 'left center', opacity: Math.min(1, f / 5) }}>Chupke</div>
        <div style={{ font: `84px/1.5 ${SCRIPTS}`, color: C.ink, ...show(15) }}>चुपके</div>
        <div style={{ font: `500 40px/1.45 ${TEXT}`, color: C.ink, marginTop: 34, maxWidth: 860, ...show(34) }}>A stealth game that puts Sarvam AI’s latest text-to-speech model to the test.</div>
      </div>
      <AbsoluteFill style={{ background: '#000', opacity: interpolate(f, [190, 209], [0, 1], clamp) }} />
    </AbsoluteFill>
  );
};

const S = ({ at, to, children }: { at: number; to: number; children: ReactNode }) => <Sequence from={at} durationInFrames={to - at}>{children}</Sequence>;

export const Trailer = () => (
  <AbsoluteFill style={{ background: C.night }}>
    <Audio src={staticFile('music.wav')} />
    <S at={0} to={90}><Dark /></S>
    <S at={90} to={165}><Shot name="gallery" /><Line>One haveli. One night.</Line></S>
    <S at={165} to={240}><Shot name="guard" /><Line>One sound, and he wakes.</Line></S>
    <S at={240} to={300}><Shot name="mithu" /><Line>So you send the parrot.</Line></S>
    <S at={300} to={360}><Shot name="mithu" from={60} blur={7} /><Choice /></S>

    <S at={360} to={480}><Shot name="shout" punch={0.12} /></S>
    <S at={360} to={418}><Way loud word="चिल्लाकर" english="Shout" color={C.shout} says="Hey! Who is over there?" /></S>
    <S at={418} to={480}><Way word="फुसफुसाकर" english="Whisper" color={C.whisper} says="Meera, the gate is clear." /></S>
    <S at={480} to={570}><Shot name="laugh" punch={0.07} /><Way word="ਹਾਸਾ" english="Laugh" color={C.lamp} says="My lord, what a funny story!" /></S>
    <S at={570} to={750}><Shot name="ghost" punch={0.07} /></S>
    <S at={570} to={686}><Way word="रडणे" english="Cry" color={C.sound} says="Leave this place. This house is mine." /></S>
    <S at={750} to={840}><Shot name="lock" punch={0.07} /><Way word="ਘੁਸਰ-ਮੁਸਰ" english="Whisper" color={C.whisper} says="Meera, the code is 4 7 1 5." /></S>
    <S at={840} to={930}><Shot name="run" punch={0.07} /><Way loud word="ಕೂಗಿ" english="Shout" color={C.shout} says="Hey! Who is over there?" /></S>
    {[360, 480, 570, 750, 840].map((at) => <S key={at} at={at} to={at + 8}><Flash power={at === 360 ? 0.95 : 0.4} /></S>)}

    <S at={930} to={1080}><Statement /></S>
    <S at={1080} to={1245}><Roll /></S>
    <S at={1245} to={1290}><Card>One parrot. <span style={{ color: C.lamp }}>Eleven languages.</span></Card></S>
    <S at={1290} to={1396}><Shot name="caught" /></S>
    <S at={1290} to={1347}><Line at={4}>One wrong sound…</Line></S>
    <S at={1350} to={1358}><Flash color="#ff3b22" power={0.55} /></S>
    <S at={1396} to={1440}><AbsoluteFill style={{ background: '#000' }} /></S>
    <S at={1440} to={1650}><Title /></S>
  </AbsoluteFill>
);
