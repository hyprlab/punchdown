"""What the name of a column says is in it. The names are those that other
apps export and people give their own sheets."""

import re

# What a column's name says it is, the likeliest first. A field of the
# catalog starts with "f:"; one the kinds here don't have is passed over.
RULES = [
    (rf"(?:{words})", targets.split())
    for words, targets in (
        (r".*\b(password|passwd|passphrase|passcode|pwd|pass|secret|api key|private key)\b.*|pin|token", "password"),
        (r"(.* )?(user ?name|login|login name|user id)|user|(admin|root) user", "username"),
        (r"(.* )?mac( addr(ess)?)?( \d+)?|(physical|hardware|ethernet|hw) address", "mac"),
        (r"(.* )?ip(v?[46])?( addr(ess)?(es)?)?( \d+)?|ips|address", "ip"),
        (r"(device|asset|item|computer|machine|vm|guest|container|app|application|service)( ?name)?", "name"),
        (r"((display|system|server) )?name|system|server|label|title", "name"),
        (r"((asset|device|item|hardware|record) )?(kind|type|category|class|role)|family", "kind f:type f:model"),
        (r"(vm ?|physical )?host|(cluster )?node|(runs|hosted) on|parent( device)?|hypervisor", "host f:hostname"),
        (r"host ?name|dns( name)?|fqdn|computer name", "f:hostname name"),
        (r"interfaces?|nic|adapter|interface name|port name", "port"),
        (r"tags?|labels|keywords|groups?", "tags"),
        (r"(asset|inventory|property|equipment) ?(tag|number|no|id|#)( number)?|barcode|tag number", "f:asset_tag"),
        (r"(.* )?serial( (number|no|num|#))?|s ?n|service ?tag", "f:serial"),
        (r"manufacturer|make|maker|brand|oem|mfg|mfr|vendor", "f:maker"),
        (r"model( ?(name|number|no))?|product( name)?|device model|part number", "f:model"),
        (r"(date )?(purchased|bought|acquired)|(purchase|acquisition|buy|order) date|date of purchase", "f:bought"),
        (r"(purchased|bought) from|supplier|reseller|seller|store|shop|retailer|vendor", "f:vendor"),
        (r"warranty.*|(end of )?support (end|expir).*", "f:warranty"),
        (r"(renew|expir).*|(end|valid) (until|to|date)", "f:renews f:expires"),
        (r"state|status|lifecycle|condition|asset status", "f:status"),
        (r"purpose|use[ds]? ?(for|case)?|function|role|usage", "f:purpose"),
        (r"used by|(assigned|issued|checked out) to|assignee|owner|user", "f:used_by"),
        (r"os|operating system|os name|os version|platform|distro|guest os", "f:os f:platform"),
        (r"cpu|processor|cpu (model|name|type)|processor (model|name|type)", "f:cpu f:cores"),
        (r"v?cpus|cores|cpu (cores|count)|(number of )?(cores|cpus|v ?cpus)", "f:cores"),
        (r"ram|memory|(total|installed|max) (ram|memory)|(ram|memory) size|mem", "f:ram"),
        (r"gpu|graphics( card)?|video ?card", "f:gpu"),
        (r"(total )?(storage|(hard ?)?(disks?|drives?)( size| space)?|hdd|ssd)", "f:storage f:drives f:disk"),
        (r"firmware.*|bios( version)?", "f:firmware"),
        (r"version|(software|app|current|installed) version|release", "f:version"),
        (r"(power|wattage|watts)( .*)?", "f:power f:watts"),
        (r"(number of |total )?ports|port count|# ports", "f:ports"),
        (r"port( number)?", "f:port"),
        (r"(.* )?(url|link|web ?(ui|site|page|interface)|gui|admin page|console)", "f:url f:project"),
        (r"ssh.*", "f:ssh"),
        (r"((vm|ct|guest) ?)?id", "f:vmid"),
        (r"vlan( ?(id|number|tag))?|vid", "f:vlan"),
        (r"subnet|cidr|network|prefix", "f:subnet"),
        (r"notes?|comments?|description|remarks?|details|info(rmation)?|body|text|content", "notes"),
        (r"documents|connected to|about|applies to|assets?|devices?", "about"),
    )
]  # fmt: skip
UNIT = re.compile(r"\(\s*([a-z]+)\s*\)\s*$|\b(?:in\s+)?(kb|mb|gb|tb|mib|gib|tib|kw|kva)$", re.I)


def plain(name: str) -> str:
    """A column's name in lower case, its words apart and its unit gone."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", UNIT.sub("", name))
    return " ".join(re.sub(r"[^\w#]+|_", " ", text).lower().split())


def unit_of(name: str) -> str:
    found = UNIT.search(name)
    return (found[1] or found[2]).lower() if found else ""


def by_name(name: str) -> list[str]:
    """Everything the name could mean, the likeliest first."""
    words = plain(name)
    return [target for rule, targets in RULES if re.fullmatch(rule, words) for target in targets]
