from PIL import Image,ImageStat
im=Image.open('KHOA_LUAN/_embedded17.png'); print(im.size, ImageStat.Stat(im).mean)
