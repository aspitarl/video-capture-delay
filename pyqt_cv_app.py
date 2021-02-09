from PyQt5 import QtGui
from PyQt5.QtWidgets import QWidget, QApplication, QLabel, QVBoxLayout, QHBoxLayout, QSlider, QLineEdit
from PyQt5.QtGui import QPixmap
import sys
import cv2
from PyQt5.QtCore import pyqtSignal, pyqtSlot, Qt, QThread
import numpy as np


import numpy as np
from PIL import ImageGrab
import win32gui
import cv2
import time

def nearest_ind(items, pivot):
    time_diff = np.abs([date - pivot for date in items])
    return time_diff.argmin(0)


class VideoThread(QThread):
    change_pixmap_signal = pyqtSignal(np.ndarray)

    def __init__(self, window_search_string):
        super().__init__()
        self._run_flag = True

        windows_list = []
        toplist = []
        def enum_win(hwnd, result):
            win_text = win32gui.GetWindowText(hwnd)
            windows_list.append((hwnd, win_text))
        win32gui.EnumWindows(enum_win, toplist)

        # Game handle
        self.game_hwnd = None
        for (hwnd, win_text) in windows_list:
            if window_search_string in win_text:
                if not 'Anaconda Prompt' in win_text:
                    self.game_hwnd = hwnd 
        
        if self.game_hwnd == None:
            window_list_strs = [t[1] for t in windows_list if len(t[1]) > 0]
            raise ValueError('Could not find ' + window_search_string + " In "+ str(window_list_strs))

        self.set_position()

        self.DELAY_SECONDS = 2

        self.frames = []
        self.times = []

    def set_position(self, buffers=[0,0,0,0]):
        """Buffers is list of [left, top, right, bottom] (same as GetWindowRect) from 0 to 1"""

        full_position = win32gui.GetWindowRect(self.game_hwnd)

        left = full_position[0]
        top = full_position[1]
        right = full_position[2]
        bottom = full_position[3]
        width = right-left
        height = top - bottom

        left_t = left + width*buffers[0]
        top_t = top - height*buffers[1]
        right_t = right - width*buffers[2]
        bottom_t = bottom + height*buffers[3]

        self.position = [left_t, top_t, right_t, bottom_t]


    def run(self):
        # capture from web cam
        # cap = cv2.VideoCapture(0)
        while self._run_flag:

            screenshot = ImageGrab.grab(self.position)
            screenshot = np.array(screenshot)

            screenshot = cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)

            screenshot_time = time.time()

            self.frames.append(screenshot)
            self.times.append(screenshot_time)

            target_time = screenshot_time - self.DELAY_SECONDS

            target_time_idx = nearest_ind(self.times, target_time )

            display_screnshot = self.frames[target_time_idx]

            self.frames = self.frames[target_time_idx:]
            self.times = self.times[target_time_idx:]


            self.change_pixmap_signal.emit(display_screnshot)

            # ret, cv_img = cap.read()
            # if ret:
            #     self.change_pixmap_signal.emit(cv_img)
        # shut down capture system
        cv2.destroyAllWindows()

    def stop(self):
        """Sets run flag to False and waits for thread to finish"""
        self._run_flag = False
        
        self.wait()


class App(QWidget):
    def __init__(self, window_search_string):
        super().__init__()
        #TODO: figure out whether window already exists to add number to tile to give unique name
        self.setWindowTitle("Video Capture Delay " + str(np.random.randint(10)))
        self.display_width = 400
        self.display_height = 300
        # create the label that holds the image
        self.image_label = QLabel(self)
        self.image_label.resize(self.display_width, self.display_height)
        # create a text label
        self.textLabel = QLabel('Webcam')

        # create the video capture thread
        self.thread = VideoThread(window_search_string)
        # connect its signal to the update_image slot
        self.thread.change_pixmap_signal.connect(self.update_image)
        # start the thread
        self.thread.start()


        self.time_display = QLineEdit()

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMaximum(15000)
        self.slider.setValue(1000)
        self.delaychanged()
        self.slider.sliderReleased.connect(self.delaychanged)

        self.window_buffer_sliders = []
        window_slider_layout = QHBoxLayout()

        for i in range(4):
            window_buffer_slider = QSlider(Qt.Horizontal)
            window_buffer_slider.sliderReleased.connect(self.change_window_size)
            window_buffer_slider.setMinimum(0)
            window_buffer_slider.setMaximum(99)
            window_slider_layout.addWidget(window_buffer_slider)
            self.window_buffer_sliders.append(window_buffer_slider)
           
        hbox = QHBoxLayout()
        hbox.addWidget(self.slider)
        
        hbox.addWidget(self.time_display)

        # create a vertical box layout and add the two labels
        vbox = QVBoxLayout()
        vbox.addWidget(self.image_label)
        vbox.addWidget(self.textLabel)
        vbox.addLayout(window_slider_layout)
        vbox.addLayout(hbox)
        # set the vbox layout as the widgets layout
        self.setLayout(vbox)

    def change_window_size(self):
        buffers = []
        for slider in self.window_buffer_sliders:
            slider_val =slider.value()/100.0
            buffers.append(slider_val)
        
        self.thread.set_position(buffers)

    def delaychanged(self):

        self.time_display.setText(str(self.slider.value()))
        self.thread.DELAY_SECONDS = self.slider.value()/1000


    def closeEvent(self, event):
        self.thread.stop()
        event.accept()

    @pyqtSlot(np.ndarray)
    def update_image(self, cv_img):
        """Updates the image_label with a new opencv image"""
        qt_img = self.convert_cv_qt(cv_img)
        self.image_label.setPixmap(qt_img)
    
    def convert_cv_qt(self, cv_img):
        """Convert from an opencv image to QPixmap"""
        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(self.display_width, self.display_height, Qt.KeepAspectRatio)
        return QPixmap.fromImage(p)
    
import argparse

if __name__=="__main__":

    

    parser = argparse.ArgumentParser(description='Window Capture.')
    parser.add_argument('string', type=str)

    args = parser.parse_args()
    window_search_string = args.string

    app = QApplication(sys.argv)
    a = App(window_search_string)
    a.show()
    sys.exit(app.exec_())