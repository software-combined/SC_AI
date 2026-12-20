"""Disposable GTK tray host for visual checks under a private session bus."""
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('DbusmenuGtk3', '0.4')
from gi.repository import DbusmenuGtk3, GLib, Gtk

WATCHER = 'org.kde.StatusNotifierWatcher'


class Host(dbus.service.Object):
    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='ss', out_signature='v')
    def Get(self, interface, name):
        if name == 'IsStatusNotifierHostRegistered':
            return dbus.Boolean(True)
        raise dbus.DBusException('Unknown property')

    @dbus.service.method(WATCHER, in_signature='s', out_signature='', sender_keyword='sender')
    def RegisterStatusNotifierItem(self, item, sender=None):
        self.name = sender if item.startswith('/') else item
        GLib.timeout_add(250, self.attach)

    def attach(self):
        self.menu = DbusmenuGtk3.Menu.new(self.name, '/MenuBar')
        GLib.timeout_add(100, self.open)

    def open(self):
        rows = self.menu.get_children()
        if len(rows) < 6:
            return True
        remote = bus.get_object(self.name, '/MenuBar')
        menu = dbus.Interface(remote, 'com.canonical.dbusmenu')
        _, layout = menu.GetLayout(0, -1, ['label', 'toggle-type'])
        labels = [props.get('label') for _, props, _ in layout[2]]
        if labels[1:] != ['Open Softcom Router', 'Update to version 1.7.1', 'About', None,
                          'Restart', 'Quit']:
            raise AssertionError('Unexpected tray commands or order')
        if any(props.get('toggle-type') for _, props, _ in layout[2]):
            raise AssertionError('Command displays a check box')
        icon = dbus.Interface(bus.get_object(self.name, '/StatusNotifierItem'), 'org.kde.StatusNotifierItem')
        icon.Activate(0, 0)
        icon.Activate(0, 0)
        self.menu.popup(None, None, None, None, 0, Gtk.get_current_event_time())
        return False


DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
host = Host(dbus.service.BusName(WATCHER, bus, do_not_queue=True), '/StatusNotifierWatcher')
print('ready', flush=True)
GLib.timeout_add_seconds(25, Gtk.main_quit)
Gtk.main()
