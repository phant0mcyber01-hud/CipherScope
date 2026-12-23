import type { RecipeStep } from './types';

export interface SamplePreset {
  id: string;
  label: string;
  label_ru: string;
  input: string;
  steps: Omit<RecipeStep, 'uid'>[];
}

export const SAMPLE_PRESETS: SamplePreset[] = [
  {
    id: 'caesar_en',
    label: 'Caesar Cipher (EN)',
    label_ru: 'Шифр Цезаря (EN)',
    input: 'Wkh txlfn eurzq ira mxpsv ryhu wkh odcb grj. Zhofrph slojulp wr FlskhuVfrsh.',
    steps: [{ op_id: 'caesar', params: { mode: 'decrypt', shift: 3, alphabet: 'EN', custom_alphabet: '' }, enabled: true, breakpoint: false }],
  },
  {
    id: 'caesar_ru',
    label: 'Caesar Cipher (RU)',
    label_ru: 'Шифр Цезаря (RU)',
    input: 'Тулезх, плу! Ахс тусезунг ылчуг Щзкгув е угдсъзп тусфхугрфхез.',
    steps: [{ op_id: 'caesar', params: { mode: 'decrypt', shift: 3, alphabet: 'RU', custom_alphabet: '' }, enabled: true, breakpoint: false }],
  },
  {
    id: 'layered_b64_xor',
    label: 'Layered: Base64 + Hex + XOR',
    label_ru: 'Цепочка: Base64 → XOR',
    input: 'ASsyKicwESEtMidiLiM7JzAnJmIyNzg4Lidj',
    steps: [
      { op_id: 'base64_decode', params: { url_safe: false, lenient: true }, enabled: true, breakpoint: false },
      { op_id: 'xor', params: { key: '42', key_format: 'hex', input_format: 'raw', output_format: 'raw' }, enabled: true, breakpoint: false },
    ],
  },
  {
    id: 'liber_primus_runes',
    label: 'Liber Primus (Runes → Latin)',
    label_ru: 'Liber Primus (Руны → Латиница)',
    input: 'ᚹᛖᛚᚳᚩᛗᛖ•ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ•ᛏᚩ•ᚦᛖ•ᚷᚱᛖᚪᛏ•ᛂᚩᚢᚱᚾᛖᚣ',
    steps: [
      { op_id: 'lp_runes_to_latin', params: { word_sep: ' ', custom_table: '' }, enabled: true, breakpoint: false },
    ],
  },
  {
    id: 'vigenere_en',
    label: 'Vigenère (key: CICADA)',
    label_ru: 'Виженер (ключ: CICADA)',
    input: 'YMNCRMG XKLJRKU VO WHG OTEDT LWWRQEA WH WLSFWO AQD VZWTK',
    steps: [
      { op_id: 'vigenere', params: { mode: 'decrypt', key: 'CICADA', alphabet: 'EN', custom_alphabet: '' }, enabled: true, breakpoint: false },
    ],
  },
  {
    id: 'enigma_vector',
    label: 'Enigma M3 (BDZGO vector)',
    label_ru: 'Энигма M3 (вектор BDZGO)',
    input: 'BDZGO',
    steps: [
      {
        op_id: 'enigma',
        params: {
          rotor_left: 'I',
          rotor_middle: 'II',
          rotor_right: 'III',
          reflector: 'B',
          positions: 'AAA',
          rings: 'AAA',
          plugboard: '',
          keep_nonalpha: true,
        },
        enabled: true,
        breakpoint: false,
      },
    ],
  },
];
