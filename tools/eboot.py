"""Patch HuneX PS Vita eboot.bin.elf UI strings in-place and pack to a rePatch-ready FSELF eboot.bin.

Works on both Fate/stay night [Realta Nua] (PCSG00122) and Fate/hollow ataraxia (PCSG00386),
since both games share the same HuneX CP932 .rodata string tables for Config hover hints,
in-game menu hints, and Save/Load confirmation dialogs.

FSELF format follows vitasdk/vita-toolchain (src/vita-make-fself/vita-make-fself.c).

usage: python -X utf8 eboot.py <in.elf> <out_eboot.bin> [orig_eboot.bin]
"""
import hashlib
import struct
import sys
import zlib
from pathlib import Path

DIGEST_CONST = bytes([
    0x62, 0x7C, 0xB1, 0x80, 0x8A, 0xB9, 0x38, 0xE3, 0x2C, 0x8C,
    0x09, 0x17, 0x08, 0x72, 0x6A, 0x57, 0x9E, 0x25, 0x86, 0xE4,
])

# Shared HuneX CP932 UI strings (F/SN + F/HA). Every English value MUST fit in <= original JP byte length.
STRINGS = {
    # Config tabs & Display
    '画面設定を行います': 'Display settings.',
    'サウンド設定を行います': 'Sound settings.',
    'ボイス設定を行います': 'Voice settings.',
    '文字設定を行います': 'Text settings.',
    '動作設定を行います': 'Playback settings.',
    '操作設定を行います': 'Control settings.',
    'ワイド画面にします': 'Use wide screen.',
    'セミワイド画面にします': 'Use semi-wide screen.',
    '4:3画面にします': 'Use 4:3 screen.',
    'ワイド時の表示範囲を自動調整しません': 'Disable wide auto-pan.',
    'ワイド時の表示範囲を自動調整します': 'Enable wide auto-pan.',
    '左右の壁紙のデザインを変更します': 'Change side wallpaper.',
    'ウィンドウのデザインを変更します': 'Change window design.',
    'ウィンドウの透明度を変更します': 'Adjust window opacity.',
    'ウィンドウを薄くします': 'Lower window opacity.',
    'ウィンドウを濃くします': 'Raise window opacity.',
    '画面設定を初期設定に戻します': 'Reset display settings.',
    # Sound
    'ＢＧＭの音量を調整します': 'Adjust BGM volume.',
    'ＢＧＭの音量を下げます': 'Lower BGM volume.',
    'ＢＧＭの音量を上げます': 'Raise BGM volume.',
    'ボイスの音量を調整します': 'Adjust voice volume.',
    'ボイスの音量を下げます': 'Lower voice volume.',
    'ボイスの音量を上げます': 'Raise voice volume.',
    'ＳＥの音量を調整します': 'Adjust SE volume.',
    'ＳＥの音量を下げます': 'Lower SE volume.',
    'ＳＥの音量を上げます': 'Raise SE volume.',
    'システムＳＥの音量を調整します': 'Adjust system SE volume.',
    'システムＳＥの音量を下げます': 'Lower system SE volume.',
    'システムＳＥの音量を上げます': 'Raise system SE volume.',
    'ＢＧＭの音量は一定にします': 'Keep BGM volume constant.',
    'ボイス再生中にＢＧＭの音量を下げて聞き易くします': 'Lower BGM volume while voices play.',
    'サウンド設定を初期設定に戻します': 'Reset sound settings.',
    '新録ＢＧＭを使用します': 'Use arranged BGM.',
    'オリジナルＢＧＭを使用します': 'Use original BGM.',
    # Voice (shared + FHA)
    '衛宮士郎のボイス出力を設定します': 'Toggle Shirou Emiya voice.',
    'セイバーのボイス出力を設定します': 'Toggle Saber voice.',
    '遠坂凛のボイス出力を設定します': 'Toggle Rin Tohsaka voice.',
    '間桐桜のボイス出力を設定します': 'Toggle Sakura Matou voice.',
    'イリヤのボイス出力を設定します': 'Toggle Illya voice.',
    '藤ねえのボイス出力を設定します': 'Toggle Fuji-nee voice.',
    '藤村大河のボイス出力を設定します': 'Toggle Taiga Fujimura voice.',
    'バゼットのボイス出力を設定します': 'Toggle Bazett voice.',
    'カレンのボイス出力を設定します': 'Toggle Caren voice.',
    'アヴェンジャーのボイス出力を設定します': 'Toggle Avenger voice.',
    'アーチャーのボイス出力を設定します': 'Toggle Archer voice.',
    'ランサーのボイス出力を設定します': 'Toggle Lancer voice.',
    'ライダーのボイス出力を設定します': 'Toggle Rider voice.',
    'キャスターのボイス出力を設定します': 'Toggle Caster voice.',
    '佐々木小次郎のボイス出力を設定します': 'Toggle Kojiro Sasaki voice.',
    'バーサーカーのボイス出力を設定します': 'Toggle Berserker voice.',
    'ギルガメッシュのボイス出力を設定します': 'Toggle Gilgamesh voice.',
    'ハサンのボイス出力を設定します': 'Toggle Hassan voice.',
    '衛宮切嗣のボイス出力を設定します': 'Toggle Kiritsugu Emiya voice.',
    '言峰綺礼のボイス出力を設定します': 'Toggle Kirei Kotomine voice.',
    '間桐慎二のボイス出力を設定します': 'Toggle Shinji Matou voice.',
    '葛木宗一郎のボイス出力を設定します': 'Toggle Soichiro Kuzuki voice.',
    '柳洞一成のボイス出力を設定します': 'Toggle Issei Ryuudou voice.',
    '間桐臓硯のボイス出力を設定します': 'Toggle Zouken Matou voice.',
    '美綴綾子のボイス出力を設定します': 'Toggle Ayako Mitsuzuri voice.',
    '三枝由紀香のボイス出力を設定します': 'Toggle Yukika Saegusa voice.',
    '蒔寺楓のボイス出力を設定します': 'Toggle Kaede Makidera voice.',
    '氷室鐘のボイス出力を設定します': 'Toggle Kane Himuro voice.',
    'セラのボイス出力を設定します': 'Toggle Sella voice.',
    'リーゼリットのボイス出力を設定します': 'Toggle Leysritt voice.',
    'その他のボイス出力を設定します': 'Toggle other voices.',
    '？？？のボイス出力を設定します': 'Toggle ??? voice.',
    '全てのボイスをミュートします': 'Mute all voices.',
    'ボイス設定を初期設定に戻します': 'Reset voice settings.',
    # Text
    'テキストの表示速度を調整します': 'Adjust text speed.',
    'テキストの表示速度を遅くします': 'Slower text speed.',
    'テキストの表示速度を速くします': 'Faster text speed.',
    '文字フォントを変更します': 'Change text font.',
    '既読文の文字の色を変更しません': 'Keep read text same color.',
    '既読文の文字の色を変更します': 'Tint read text.',
    '文字の縁取りを外します': 'Disable text outline.',
    '文字に縁取りを付けます': 'Enable text outline.',
    '文字の影を外します': 'Text shadow off.',
    '文字に影を付けます': 'Text shadow on.',
    '文字設定を初期設定に戻します': 'Reset text settings.',
    # Playback & Controls
    'オートモードの速度を調整します': 'Adjust Auto mode speed.',
    'オートモードの速度を遅くします': 'Slower Auto mode speed.',
    'オートモードの速度を速くします': 'Faster Auto mode speed.',
    '全ての文章をスキップ可能にします': 'Skip all text.',
    '既読の文章のみスキップ可能にします': 'Skip read text only.',
    '選択肢でスキップを解除しません': 'Keep skipping at choices.',
    '選択肢でスキップを解除します': 'Stop skipping at choices.',
    '選択肢で自動クイックセーブします': 'Auto quick-save at choices.',
    'チャプターの頭で自動クイックセーブします': 'Auto quick-save each chapter.',
    'ヘルプウィンドウを表示しません': 'Hide help tooltips.',
    'ヘルプウィンドウを表示します': 'Show help tooltips.',
    '動作設定を初期設定に戻します': 'Reset playback settings.',
    '背面タッチ操作をＯＦＦにします': 'Disable rear touch.',
    '背面タッチ操作をＯＮにします': 'Enable rear touch.',
    'ボタン設定を変更します': 'Change button layout.',
    '操作設定を初期設定に戻します': 'Reset control settings.',
    # FHA Ticket Counter / Title / Extra hover hints
    'このチケットでゲームを始めます。': 'Start the game with this ticket.',
    'チケットをコピーします。': 'Copy this ticket.',
    'チケットを捨てます。\n(注意: 一度捨てると元に戻せません)': 'Delete this ticket.\n(Note: Cannot be undone.)',
    'ゲームを最初から始めます。\n(フラグは継承されます)': 'Start from the beginning.\n(Flags are kept.)',
    '前回中断した時点からゲームを始めます。': 'Resume from where you last stopped.',
    'ゲーム設定を変更します。': 'Change game settings.',
    '拡張メニューを開きます。\n(ギャラリー、サウンドテスト等)': 'Open Extra menu.\n(Gallery, Sound Test, etc.)',
    'スペシャルメニューを開きます。\n(ミニゲーム等)': 'Open Special menu.\n(Minigames, etc.)',
    '入り口へ戻ります。': 'Return to counter.',
    'イベント画像を閲覧できます。': 'View event CGs.',
    'BGM、効果音を聴けます。': 'Listen to BGM & SE.',
    'ムービーを視聴できます。': 'Watch movies.',
    'シーン回想が行えます。': 'Replay scenes.',
    'タイトルメニューへ戻ります。': 'Return to the title menu.',
    'タイトルメニューへ戻ります': 'Return to title menu.',
    'フローチャートからシーンを回想することができます': 'Replay scenes from the Flowchart.',
    '用語集を閲覧できます': 'View the glossary.',
    # Confirmation dialogs (shared F/SN + F/HA)
    'ロードしますか？': 'Load this data?',
    'セーブしますか？': 'Save this data?',
    '上書きしますか？': 'Overwrite save?',
    'システムデータをロードしますか？': 'Load system data?',
    'システムデータをセーブしますか？': 'Save system data?',
    'システムデータを上書きしますか？': 'Overwrite system data?',
    'フォーマットを実行しますか？': 'Format save data?',
    'セーブをキャンセルしますか？': 'Cancel saving?',
    'タイトルに戻りますか？': 'Return to Title?',
    'クイックロードしますか？': 'Load Quick Save?',
    '次のチャプターまでジャンプしますか？': 'Jump to next chapter?',
    '前のチャプターまで戻りますか？': 'Return to prev chapter?',
    'このシーンをスキップしますか？': 'Skip this scene?',
    'このシーンの先頭に戻りますか？': 'Restart this scene?',
    'シーン回想の選択画面に戻りますか？': 'Return to Scene Select?',
    '名前を初期化しますか？': 'Reset name?',
    'セーブをせずに終了してもよろしいですか？': 'Exit without saving?',
    '画面の色味をPCH-2000向けに調整しますか？': 'Adjust colors for PCH-2000?',
    'カラースペース設定がワイドの時に^最適な色調整を行いますか？': 'Optimize colors when color space^is set to Wide?',
    '色調整をノーマルに戻しますか？': 'Reset colors to normal?',
    'クリアデータをセーブしますか？^(クリアデータをロードするとステータスを引き継いでゲームを開始します)':
        'Save Clear Data?^(Load Clear Data to carry over your status.)',
    'セーブデータ削除ユーティリティを起動しますか？': 'Launch save delete utility?',
    '選択した場所からシーン回想を開始しますか？^（黄緑のマスまで再生できます）':
        'Start Scene Replay from here?^(Plays up to the green tile.)',
    'BGMをアレンジバージョンに変更しますか？': 'Switch to Arranged BGM?',
    'BGMをオリジナルバージョンに変更しますか？': 'Switch to Original BGM?',
    '凛ルートを開放します。^一度開放をすると元の状態に戻す事が出来ません。^よろしいでしょうか？':
        'Unlock Rin route?^This cannot be undone.^Proceed?',
    '桜ルートを開放します。^一度開放をすると元の状態に戻す事が出来ません。^よろしいでしょうか？':
        'Unlock Sakura route?^This cannot be undone.^Proceed?',
    '復元できませんが、消去してもよろしいですか？': 'Delete this ticket? (Cannot be undone.)',
    'チケットをコピーしてもよろしいですか？': 'Copy this ticket?',
    '前回中断したところからやり直せなくなりますが、よろしいですか？':
        'Your resume point will be lost. Proceed?',
    # In-game menu & playback bar hover hints
    '取得済みのフラグ一覧を表示します': 'View unlocked flags.',
    'セーブしてタイトルに戻ります': 'Save and return to Title.',
    'シーン再生メニューに戻ります': 'Return to Scene Play.',
    'セーブします': 'Save game.',
    'ロードします': 'Load game.',
    '環境設定を行います': 'Open Config.',
    'ステータス画面を開きます': 'Open Status screen.',
    '武器情報画面を開きます': 'Open Weapons screen.',
    'フローチャートを開きます': 'Open Flowchart.',
    'システムデータをセーブします': 'Save system data.',
    'タイトルに戻ります': 'Return to Title.',
    'メニューを閉じます': 'Close menu.',
    '前のチャプターまでジャンプします': 'Jump to prev chapter.',
    'このシーンの先頭までジャンプします': 'Jump to start of scene.',
    '押している間早戻しします': 'Hold to rewind.',
    'オートモードのＯＮ，ＯＦＦを行います': 'Toggle Auto mode.',
    '押している間早送りします': 'Hold to fast-forward.',
    '次のチャプターまでジャンプします': 'Jump to next chapter.',
    'クイックセーブを行います': 'Quick Save.',
    'クイックロードを行います': 'Quick Load.',
    'ボイスを再生します': 'Replay voice.',
    # Save/Load pages & memory card
    '１ページに移動します': 'Go to Page 1.',
    '２ページに移動します': 'Go to Page 2.',
    '３ページに移動します': 'Go to Page 3.',
    '４ページに移動します': 'Go to Page 4.',
    '５ページに移動します': 'Go to Page 5.',
    '６ページに移動します': 'Go to Page 6.',
    '７ページに移動します': 'Go to Page 7.',
    '８ページに移動します': 'Go to Page 8.',
    '９ページに移動します': 'Go to Page 9.',
    '10ページに移動します': 'Go to Page 10.',
    'クイックセーブ画面に移動します': 'Go to Quick Save.',
    'クイックロード画面に移動します': 'Go to Quick Load.',
    # FSN Title & Extra screen hovers
    'セーブした場面から再開します': 'Resume from saved data.',
    '最初から始めます': 'Start new game.',
    'プレイの設定を変更します': 'Change game settings.',
    '特別メニューへ切り替えます': 'Open Extra menu.',
    'ＣＧを鑑賞します': 'View CG gallery.',
    '音楽を鑑賞します': 'Listen to music.',
    'ムービーを鑑賞します': 'Watch movies.',
    'ＥＤ ＬＩＳＴを閲覧します': 'View Ending List.',
    'プロローグを開始します': 'Start the Prologue.',
    'ステータスを閲覧します': 'View Servant Status.',
    '武器情報を閲覧します': 'View Weapons info.',
    'タイガー道場スペシャル': 'Tiger Dojo Special',
    'ミニ劇場その１': 'Mini-Theater 1',
    'ミニ劇場その２': 'Mini-Theater 2',
    'ミニ劇場その３': 'Mini-Theater 3',
    'プロローグをもう一度見れます': 'Replay the Prologue.',
    'イベントグラフィックが閲覧できます': 'View event CG gallery.',
    '音楽、効果音を聞けます': 'Listen to BGM & SE.',
    'ムービーを閲覧できます': 'Watch movies.',
    'クリアしたエンディング等を閲覧できます': 'View cleared endings & Tiger Stamps.',
    'サーヴァントのステータスを閲覧できます': 'View Servant status.',
    '武器辞典を閲覧できます': 'View Weapons list.',
    '凛ルートを開放しました': 'Rin route unlocked.',
    '桜ルートを開放しました': 'Sakura route unlocked.',
    # FSN Flowchart Prologue & Epilogue titles
    '2日前 - プロローグ\r\n': 'Prologue: -2 Days\r\n',
    '1日前 - プロローグ\r\n': 'Prologue: -1 Day\r\n',
    '当日 - プロローグ\r\n': 'Prologue: Day 0\r\n',
    'セイバーエピローグ': 'Saber Epilogue',
    '凛エピローグ': 'Rin Ending',
    '凛エピローグ（トゥルー）': 'Rin Epilogue (True)',
    '桜エピローグ': 'Sakura End',
    '桜エピローグ（トゥルー）': 'Sakura Epilogue (True)',
    # Save/Load / Memory card quick popups
    '^メモリーカードをチェックしています。': '^Checking memory card...',
    '^メモリーカードがセットされていません。': '^No memory card inserted.',
    '^セーブデータがありません。': '^No save data found.',
    'メモリーカードの空き容量が不足しています。^セーブするには空き容量が２ＭＢ以上必要です。':
        'Not enough free space on memory card.^At least 2 MB is required to save.',
    '^メモリーカードがフォーマットされていません。': '^Memory card is not formatted.',
    '^フォーマットを実行しますか？': '^Format memory card?',
    '^フォーマットに失敗しました。': '^Format failed.',
    'フォーマット中です。\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000^メモリーカードを抜き差ししないでください。':
        'Formatting...^Do not remove the memory card.',
    '^セーブを続行しますか？': '^Continue saving?',
    '^ロードを続行しますか？': '^Continue loading?',
    '^セーブデータをロード中です。': '^Loading save data...',
    'セーブデータのロードに失敗しました。\u3000\u3000\u3000\u3000^セーブデータが破損している可能性があります。':
        'Failed to load save data.^The save data may be corrupted.',
    'メモリーカードがセットされていません。\u3000\u3000^セーブするには空き容量が２ＭＢ以上必要です。':
        'No memory card inserted.^At least 2 MB is required to save.',
    'フォーマットされていないメモリーカードです。セーブするには空き容量が２ＭＢ以上必要です。':
        'Memory card is unformatted. At least 2 MB free space is required to save.',
    '^このまま開始しますか？': '^Start anyway?',
    '^セーブデータのロードに成功しました。': '^Save data loaded.',
    '^セーブ中です。': '^Saving...',
    '^セーブが終了しました。': '^Save complete.',
    '^セーブに失敗しました。': '^Save failed.',
    '^システムデータのセーブに失敗しました。': '^Failed to save system data.',
    '^システムデータをセーブしますか？': '^Save system data?',
    '^ロードしますか？': '^Load this data?',
    '^セーブしますか？': '^Save this data?',
    '^上書きしますか？': '^Overwrite save?',
    '^システムデータがありません。': '^No system data found.',
    '^フォーマットに成功しました。': '^Format complete.',
    '^システムデータをロードしますか？': '^Load system data?',
    '^システムデータをロード中です。': '^Loading system data...',
    '^システムデータのロードに成功しました。': '^System data loaded.',
    '^システムデータのロードに失敗しました。': '^Failed to load system data.',
    'セーブデータのチェックに失敗しました。\u3000\u3000\u3000^セーブデータが破損している可能性があります。':
        'Save data check failed.^The save data may be corrupted.',
    '^セーブデータをチェックしています。': '^Checking save data...',
    '^セーブをキャンセルしますか？': '^Cancel saving?',
    '^ロード可能なセーブデータがありません。': '^No loadable save data found.',
    '^セーブデータのチェックを行います。\u3000\u3000\u3000\u3000\u3000\u3000^': '^Checking save data...^',
    'セーブに失敗しました。再度セーブを開始します。^○ボタンを押してください\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000':
        'Save failed. Retrying save.^Press the Circle button.',
    'メモリースティックΘがセットされていません': 'No memory card inserted.',
    'チェック中です': 'Checking...',
}


def patch_elf(elf: bytearray) -> int:
    """Replace matched NUL-terminated CP932 strings in-place (NUL-padded to exact original length)."""
    hits = 0
    for jp, en in STRINGS.items():
        jb = jp.encode('cp932') + b'\x00'
        eb = en.encode('cp932') + b'\x00'
        if len(eb) > len(jb):
            raise ValueError(f'Too long ({len(eb)-1}B > {len(jb)-1}B): {jp!r} -> {en!r}')
        padded = eb + b'\x00' * (len(jb) - len(eb))
        pos = 0
        while True:
            i = elf.find(jb, pos)
            if i < 0:
                break
            # Require NUL (or start) immediately before string so we never patch a suffix of a longer string
            if i == 0 or elf[i - 1] == 0:
                elf[i:i + len(jb)] = padded
                hits += 1
            pos = i + 1
    return hits


def make_fself(elf_bytes: bytes, orig_eboot: bytes | None = None, compressed: bool = True) -> bytes:
    """Pack a Vita ELF into a decrypted FSELF eboot.bin (exact port of vita-make-fself.c)."""
    ehdr_fmt = '<16sHHIIIIIHHHHHH'
    (e_ident, e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
     e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from(ehdr_fmt, elf_bytes, 0)
    assert e_ident[:4] == b'\x7fELF', 'Not an ELF file'

    elf_digest = hashlib.sha256(elf_bytes).digest()

    HEADER_LEN = 0x1000
    SCE_HDR_SZ = 0x80
    APPINFO_SZ = 0x20
    EHDR_SZ = 0x34
    PHDR_SZ = 0x20
    SINFO_SZ = 0x20
    SCEVER_SZ = 0x10
    C4_SZ, C5_SZ, C6_SZ, C7_SZ = 0x50, 0x110, 0x110, 0x50

    appinfo_off = 0x80
    elf_off = SCE_HDR_SZ + APPINFO_SZ  # 0xA0
    phdr_off = (elf_off + EHDR_SZ + 0xF) & ~0xF  # 0xE0
    sec_info_off = phdr_off + PHDR_SZ * e_phnum
    scever_off = sec_info_off + SINFO_SZ * e_phnum
    cinfo_off = scever_off + SCEVER_SZ
    cinfo_sz = C4_SZ + C5_SZ + C6_SZ + C7_SZ

    out = bytearray(HEADER_LEN)

    # Preserve retail SCE_appinfo (authid, vendor_id, self_type, version) if orig_eboot is provided
    if orig_eboot and orig_eboot[:4] == b'SCE\x00':
        orig_app_off, = struct.unpack_from('<Q', orig_eboot, 0x38)
        appinfo = orig_eboot[orig_app_off:orig_app_off + APPINFO_SZ]
    else:
        appinfo = struct.pack('<QIIQQ', 0x2F00000000000001, 0, 8, 0x1000000000000, 0)
    out[appinfo_off:appinfo_off + APPINFO_SZ] = appinfo

    # ELF header inside SELF
    my_ehdr = struct.pack(
        ehdr_fmt, b'\x7fELF\x01\x01\x01' + b'\x00' * 9,
        e_type, 0x28, 1, e_entry, 0x34, 0, 0x05000000,
        0x34, 0x20, e_phnum, 0, 0, 0,
    )
    out[elf_off:elf_off + EHDR_SZ] = my_ehdr

    # Program headers + segment data
    phdrs = []
    for i in range(e_phnum):
        ph = list(struct.unpack_from('<IIIIIIII', elf_bytes, e_phoff + i * e_phentsize))
        if ph[7] > 0x1000:
            ph[7] = 0x1000
        phdrs.append(ph)
        struct.pack_into('<IIIIIIII', out, phdr_off + i * PHDR_SZ, *ph)

    # SCE_version
    struct.pack_into('<IIII', out, scever_off, 1, 0, 16, 0)

    # Control infos 4, 5, 6, 7
    c4 = struct.pack('<IIII20s32sIQ', 4, C4_SZ, 1, 0, DIGEST_CONST, elf_digest, 0, 0)
    c5 = struct.pack('<IIII', 5, C5_SZ, 1, 0) + b'\x00' * 0x100
    c6 = struct.pack('<IIII', 6, C6_SZ, 1, 0) + struct.pack('<I', 1) + b'\x00' * (0x100 - 4)
    c7 = struct.pack('<IIII', 7, C7_SZ, 0, 0) + b'\x00' * 0x40
    out[cinfo_off:cinfo_off + cinfo_sz] = c4 + c5 + c6 + c7

    # Append segments starting at 0x1000
    for i, ph in enumerate(phdrs):
        p_offset, p_filesz = ph[1], ph[4]
        seg_raw = elf_bytes[p_offset:p_offset + p_filesz]
        seg_off = len(out)
        if compressed:
            payload = zlib.compress(seg_raw, 9)
            comp = 2
        else:
            payload = seg_raw
            comp = 1
        pad4 = ((len(payload) + 3) & ~3) - len(payload)
        out.extend(payload)
        out.extend(b'\x00' * pad4)
        seg_len = len(payload) + pad4
        struct.pack_into('<QQQQ', out, sec_info_off + i * SINFO_SZ, seg_off, seg_len, comp, 2)
        if i + 1 != e_phnum:
            pad16 = (0x10 - (len(out) & 0xF)) & 0xF
            out.extend(b'\x00' * pad16)

    # Final SCE_header
    sce_hdr = struct.pack(
        '<IIHHIQQQQQQQQQQQQQQ',
        0x00454353, 3, 0xC0, 1, 0x600,
        HEADER_LEN, len(elf_bytes), len(out), 0, 4,
        appinfo_off, elf_off, phdr_off, 0, sec_info_off,
        scever_off, cinfo_off, cinfo_sz, 0,
    )
    assert len(sce_hdr) == SCE_HDR_SZ
    out[0:SCE_HDR_SZ] = sce_hdr
    return bytes(out)


def _po_table(po_path: Path) -> dict[str, str]:
    import re, unicodedata
    text = po_path.read_text(encoding='utf-8')
    unq = lambda block: ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', block)).replace('\\"', '"').replace('\\n', ' ')
    tkey = lambda s: ''.join(c for c in unicodedata.normalize('NFKC', s) if unicodedata.category(c)[0] in 'LN')
    pairs = re.findall(r'^msgid ((?:".*"\n)+)msgstr ((?:".*"\n?)+)', text, re.M)
    return {tkey(unq(i)): unq(t) for i, t in pairs if unq(t)}


def _fit_title(en: str, limit: int) -> bytes:
    import unicodedata
    en = unicodedata.normalize('NFKC', en)
    en = unicodedata.normalize('NFKD', en).encode('ascii', 'ignore').decode().strip()
    en = en.replace(' / ', '/').replace(' ~ ', '~').replace(' - ', '-')
    if len(en) > limit:
        en = en.replace('Day ', 'D').replace('Morning', 'AM').replace('Afternoon', 'PM')
    if len(en) > limit:
        cut = en[:max(1, limit - 3)]
        sp = cut.rfind(' ')
        en = (cut[:sp] if sp > limit // 2 else cut).rstrip(' -/:,') + '...'
    return en[:limit].encode('ascii')


def patch_flowchart_titles(elf: bytearray, po_path: Path) -> int:
    """Translate \\r\\n-terminated Flowchart titles in F/SN's ELF using a .po table (in-place)."""
    import unicodedata
    table = _po_table(po_path)
    tkey = lambda s: ''.join(c for c in unicodedata.normalize('NFKC', s) if unicodedata.category(c)[0] in 'LN')
    hits, pos, end = 0, 0x180000, min(len(elf), 0x1b6000)
    while pos < end:
        while pos < end and elf[pos] == 0:
            pos += 1
        if pos >= end:
            break
        nul = elf.find(b'\x00', pos, end)
        if nul < 0:
            break
        chunk = bytes(elf[pos:nul])
        if chunk.endswith(b'\r\n'):
            try:
                jp = chunk[:-2].decode('cp932')
                if any('\u3040' <= c <= '\u9fff' for c in jp):
                    en = table.get(tkey(jp))
                    if en:
                        # Measure total NUL-padded slot before next 4-byte-aligned string
                        slot_end = nul + 1
                        while slot_end < end and elf[slot_end] == 0:
                            slot_end += 1
                        # Leave at least 1 NUL terminator (aligned down if needed)
                        avail = max(len(chunk) - 2, (slot_end - pos - 1) - 2)
                        eb = _fit_title(en, avail) + b'\r\n\x00'
                        elf[pos:pos + len(eb)] = eb
                        elf[pos + len(eb):nul + 1] = b'\x00' * max(0, (nul + 1) - (pos + len(eb)))
                        hits += 1
            except UnicodeDecodeError:
                pass
        pos = nul + 1
    return hits


def main(in_elf, out_eboot, orig_eboot=None, po_file=None):
    elf = bytearray(Path(in_elf).read_bytes())
    hits = patch_elf(elf)
    fc_hits = patch_flowchart_titles(elf, Path(po_file)) if po_file else 0
    orig = Path(orig_eboot).read_bytes() if orig_eboot else None
    fself = make_fself(bytes(elf), orig, compressed=True)
    Path(out_eboot).write_bytes(fself)
    print(f'Patched {hits} UI strings + {fc_hits} flowchart titles -> {out_eboot} ({len(fself):,d} B FSELF)')


if __name__ == '__main__':
    main(*sys.argv[1:])
