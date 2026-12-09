# くらんぽ版『吾妻鏡』挿絵ギャラリー

[挿絵ギャラリー](https://djnaoyaman.github.io/kuranpo-azumakagami-images/)では、[くらんぽ版『吾妻鏡』](https://djnaoyaman.github.io/kuranpo/azumakagami/)の挿絵を巻・話数・題名で探せます。ギャラリーは公開済みの画像と各話の本文へリンクします。

## 目録の更新

『吾妻鏡』の本文が配信され、本文と画像の実URLを確認したコミットを指定します。

```sh
python3 -B tools/build-gallery-catalog.py /path/to/kuranpo DEPLOYED_COMMIT gallery-data.json
python3 -B tools/build-gallery-index.py gallery-data.json .
```

巻別のHTMLと画像サイトマップを目録から生成します。巻別HTMLには、話数・題名・場面を含む画像説明と各話の本文リンクが入ります。新しい話数と代表的な画像URLを確認し、GitHub Pagesへ反映します。既存の画像ファイルと配信パスは維持します。
