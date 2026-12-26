"""Tiles, Hyprlab's dashboard, kept in step with the library: a service there
is matched with a piece of hardware or software here, and what changes in one
is changed in the other, or waits for someone to say so.

models    what is matched (TilesLink) and what waits or was changed (TilesItem)
client    talking to Tiles, and the connection's settings
fields    the parts both keep: reading each off a service or an asset, writing it;
          icon_names, an icon as either app writes it
marks     what a service or an asset can be told by; kinds: what a new one likely is
matching  which asset a service likely is, and why
bring     matching, and adding records for the rest: tried first, then made
sync      one round: what changed on either side since the last;
          compare, one service and its asset
tank      what waits, and deciding it
loop      the thread that goes round
record    the connection of one record, managed on its page
settings  Settings > Tiles and its wizard; routes: the page of what waits
"""
