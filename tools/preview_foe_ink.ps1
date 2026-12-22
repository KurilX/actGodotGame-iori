# Windows-only editorial sheet from real imported source textures, not concept art.
# All characters use campaign scale (Ori 300px source rendered at 80px).
[CmdletBinding()]param()
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=Split-Path -Parent $PSScriptRoot
$dst=Join-Path $root '.godot/foe-ink-review'
[IO.Directory]::CreateDirectory($dst)|Out-Null
function C($s){[Drawing.ColorTranslator]::FromHtml($s)}
function B($s){[Drawing.SolidBrush]::new((C $s))}
function T($g,[string]$v,$x,$y,$size,$color,$bold=$false){
 $style=if($bold){[Drawing.FontStyle]::Bold}else{[Drawing.FontStyle]::Regular}
 $f=[Drawing.Font]::new('Microsoft YaHei UI',[float]$size,$style,[Drawing.GraphicsUnit]::Pixel)
 $brush=B $color
 $g.DrawString($v,$f,$brush,[single]$x,[single]$y)
 $f.Dispose();$brush.Dispose()
}
function rect($g,$x,$y,$w,$h,$s){$brush=B $s;$g.FillRectangle($brush,$x,$y,$w,$h);$brush.Dispose()}
function bg($g,$w,$h){$g.Clear((C '#151827'));$g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit}
function sprite($g,$path,$cx,$base,$scale){
 $i=[Drawing.Bitmap]::new((Join-Path $root $path))
 $w=[int][Math]::Round($i.Width*$scale);$h=[int][Math]::Round($i.Height*$scale)
 $d=[Drawing.Rectangle]::new([int]($cx-$w/2),[int]($base-$h),$w,$h)
 $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
 $g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::Half
 $g.DrawImage($i,$d,0,0,$i.Width,$i.Height,[Drawing.GraphicsUnit]::Pixel);$i.Dispose()
}
$regions=Get-Content -Raw -Encoding UTF8 (Join-Path $root 'levels/thread.json') | ConvertFrom-Json
$hero='art/characters/ori/frames/ori_idle_0.png'
$bmp=[Drawing.Bitmap]::new(1150,1628);$g=[Drawing.Graphics]::FromImage($bmp);bg $g 1150 1628
T $g '织  /  十二道天痕' 25 20 34 '#f5e9d7' $true
T $g '敌影手记    ·    全员立绘' 28 66 19 '#d4b3c3'
T $g '12 章 × 4 位战役敌人  +  4 位旧关卡敌人' 672 31 20 '#f5e9d7' $true
T $g '每栏左起：织、地面、飞行、重型、领主。以同一游戏比例对照。' 517 73 16 '#c1c5d7'
for($z=0;$z -lt 12;$z++){
 $r=$regions[$z];$x=24+($z%2)*557;$y=125+[int][math]::Floor($z/2)*217
 rect $g $x $y 543 200 '#23263a';rect $g $x $y 4 31 ('#'+$r.palette[0])
 T $g ('{0:00}   {1}' -f ($z+1),$r.name) ($x+12) ($y+5) 19 '#f1e8d7' $true
 $tag='{0:00}' -f $z
 $base=$y+153
 rect $g ($x+11) ($base+1) 521 1 '#515773'
 $xp=@(35,117,211,309,445);$names=@('织',$r.mobs[0],$r.mobs[1],$r.mobs[2],$r.boss)
 sprite $g $hero ($x+$xp[0]) $base .266667
 foreach($i in 0..3){
   $nn=if($i -eq 3){"lords_$tag"}else{"mob$($i)_$tag"}
   sprite $g "art/thread/$nn.png" ($x+$xp[$i+1]) $base 1
 }
 foreach($i in 0..4){T $g $names[$i] ($x+$xp[$i]-[math]::Min(7,$names[$i].Length)*7) ($base+11) 14 '#d4d6e2'}
}
$y=1427;rect $g 24 $y 1100 175 '#282739';T $g '旧关卡   /   GREYBOX' 39 ($y+9) 18 '#efdfcf' $true
$ids=@('mossling','lanternbug','stonepaw','warden');$nm=@('苔团','灯笼虫','石守','守门人')
foreach($j in 0..3){$xx=142+$j*246;$base=$y+140;$dir=if($j -eq 3){'boss'}else{'enemies'};sprite $g "art/$dir/frames/$($ids[$j])_idle_0.png" $xx $base 1;T $g $nm[$j] ($xx-19) ($base+4) 14 '#d0d3e2'}
$bmp.Save((Join-Path $dst 'Iori-52-enemy-roster.png'),[Drawing.Imaging.ImageFormat]::Png);$g.Dispose();$bmp.Dispose()
$bmp=[Drawing.Bitmap]::new(1140,548);$g=[Drawing.Graphics]::FromImage($bmp);bg $g 1140 548
T $g '月瓷庭  /  抬手前，先看轮廓' 26 15 31 '#f3e8d8' $true
T $g '同尺度立绘与招式分解 · 从本分支 PNG 直接排版，非游戏截图' 29 63 17 '#c7c8dd'
rect $g 22 104 1096 225 '#282b3f';rect $g 37 289 1064 1 '#5a5e76'
$ids=@($hero,'art/thread/mob0_00.png','art/thread/mob1_00.png','art/thread/mob2_00.png','art/thread/lords_00.png')
$nm=@('织  /  主角原画','月苔兔','灯芯虫','青瓷龟','瓷面的守夜人');$xp=@(107,304,508,704,945)
foreach($j in 0..4){$s=if($j -eq 0){.426667}else{1.6};sprite $g $ids[$j] $xp[$j] 289 $s;T $g $nm[$j] ($xp[$j]-$nm[$j].Length*8) 298 16 '#f0e3d8'}
T $g '守夜人  /  动作关键姿势' 27 342 20 '#e5c7cb' $true
$poses=@('art/thread/lords_00.png','art/thread/foe_motion/z00_r3_coil.png','art/thread/pose0_00.png','art/thread/pose1_00.png','art/thread/foe_motion/z00_r3_follow.png','art/thread/foe_motion/z00_r3_recover.png');$label=@('中立','蓄势','预警','出手','追势','收招')
foreach($j in 0..5){$xx=105+$j*185;sprite $g $poses[$j] $xx 490 1;T $g $label[$j] ($xx-15) 506 15 '#c5c8db'}
$bmp.Save((Join-Path $dst 'Iori-first-chapter-pose-study.png'),[Drawing.Imaging.ImageFormat]::Png);$g.Dispose();$bmp.Dispose()
